using System.Globalization;
using System.Net;
using System.Text.Json.Serialization;
using static Hola.Sdk.PlatformData;

namespace Hola.Sdk;

/// <summary>存档摘要，Size 为原始字节数。</summary>
public sealed record CloudSlot(string Slot, string Version, [property: JsonRequired] int Size, DateTimeOffset UpdatedUtc);

/// <summary>当前账号在本应用保存的原始内容及版本。</summary>
public sealed record CloudSave(string Slot, string Version, byte[] Data, DateTimeOffset UpdatedUtc);

/// <summary>一次写入确认。Version 为该次操作产生的版本。</summary>
public sealed record CloudReceipt(string OperationId, string Slot, string Version, [property: JsonRequired] int Size,
    DateTimeOffset UpdatedUtc);

/// <summary>成就的累计进度和固定目标。</summary>
public sealed record Achievement(string Key, [property: JsonRequired] int Progress, int Target, DateTimeOffset UpdatedUtc)
{
    /// <summary>是否已达成目标。</summary>
    public bool Unlocked => Progress == Target;
}

/// <summary>成就上报回执，进度取历史最高值。</summary>
public sealed record AchievementReceipt(string OperationId, string Key, [property: JsonRequired] int Progress, int Target,
    DateTimeOffset UpdatedUtc)
{
    /// <summary>是否已达成目标。</summary>
    public bool Unlocked => Progress == Target;
}

/// <summary>榜单中的一行，排名从 1 开始。</summary>
public sealed record AppLeaderboardEntry(int Rank, string Name, [property: JsonRequired] int Score,
    [property: JsonRequired] bool IsMe);

/// <summary>指定榜单、赛季和范围的前若干名。</summary>
public sealed record Leaderboard(string Board, string Season, string Audience, IReadOnlyList<AppLeaderboardEntry> Entries);

/// <summary>本次提交的分数、全期最高分和本月最高分。</summary>
public sealed record ScoreReceipt(string OperationId, string Board, [property: JsonRequired] int Score,
    [property: JsonRequired] int BestScore, string Season, [property: JsonRequired] int SeasonBestScore);

internal sealed record CloudWrite(string OperationId, string ExpectedVersion, byte[] Data);
internal sealed record AchievementWrite(string OperationId, int Progress, int Target);
internal sealed record ScoreWrite(string OperationId, int Score);

[JsonSourceGenerationOptions(GenerationMode = JsonSourceGenerationMode.Metadata,
    PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase)]
[JsonSerializable(typeof(TicketRequest))]
[JsonSerializable(typeof(FriendPage))]
[JsonSerializable(typeof(SharedQuery))]
[JsonSerializable(typeof(SharedPage))]
[JsonSerializable(typeof(SharedSave))]
[JsonSerializable(typeof(SharedDelete))]
[JsonSerializable(typeof(SharedLike))]
[JsonSerializable(typeof(SharedReceipt))]
[JsonSerializable(typeof(CloudWrite))]
[JsonSerializable(typeof(CloudSlot[]))]
[JsonSerializable(typeof(CloudSave))]
[JsonSerializable(typeof(CloudReceipt))]
[JsonSerializable(typeof(AchievementWrite))]
[JsonSerializable(typeof(Achievement[]))]
[JsonSerializable(typeof(AchievementReceipt))]
[JsonSerializable(typeof(ScoreWrite))]
[JsonSerializable(typeof(ScoreReceipt))]
[JsonSerializable(typeof(Leaderboard))]
internal partial class PlatformJson : JsonSerializerContext { }

internal static class PlatformData
{
    internal const string CloudPath = "api/platform/cloud";
    internal const string AchievementsPath = "api/platform/achievements";
    internal const string BoardsPath = "api/platform/leaderboards";
    internal const int MaxBytes = 1024 * 1024;
    internal const int ResponseLimit = 2 * 1024 * 1024; // Includes the base64 expansion of a full slot.
    internal const int MaxValue = 1_000_000_000;

    internal static bool ValidKey(string? key) => key is { Length: > 0 and <= 48 } && char.IsAsciiLetterLower(key[0])
        && key.All(c => char.IsAsciiLetterLower(c) || char.IsAsciiDigit(c) || c is '_' or '-');

    internal static string Key(string key) => ValidKey(key) ? key :
        throw new ArgumentException("标识须以小写字母开头，只含小写字母、数字、下划线或连字符，最多 48 位。", nameof(key));

    internal static string Operation(string? id) => id is null ? Guid.NewGuid().ToString("N") :
        PlatformProfile.ValidId(id) ? id : throw new ArgumentException("操作编号须为非全零的 32 位小写十六进制。", nameof(id));

    internal static bool ValidTime(DateTimeOffset time) => time != default && time.Offset == TimeSpan.Zero;
    internal static InvalidDataException Invalid() => new("应用数据响应不完整或与请求不符，请核对原操作。");

    internal static string? RequiredScope(HttpMethod verb, string path)
    {
        if (verb == HttpMethod.Post && path is "api/platform/shared/query" or "api/platform/shared/save"
            or "api/platform/shared/delete" or "api/platform/shared/like") return "shared";
        if (verb == HttpMethod.Get && (path == PlatformFriends.Path ||
            path.StartsWith(PlatformFriends.Path + "?", StringComparison.Ordinal))) return "friends";
        if (verb == HttpMethod.Get && path == CloudPath) return "cloud.save";
        if (verb == HttpMethod.Get && path == AchievementsPath) return "achievements";
        var separator = path.LastIndexOf('/');
        if (separator < 0) return null;
        var resource = path[..separator];
        var name = path[(separator + 1)..];
        var query = name.IndexOf('?');
        if (resource == BoardsPath && verb == HttpMethod.Get && query >= 0) name = name[..query];
        if (!ValidKey(name)) return null;
        return resource switch
        {
            CloudPath when verb == HttpMethod.Get || verb == HttpMethod.Put => "cloud.save",
            AchievementsPath when verb == HttpMethod.Put => "achievements",
            BoardsPath when verb == HttpMethod.Get || verb == HttpMethod.Post => "leaderboards",
            _ => null
        };
    }
}

/// <summary>读写本应用的个人云存档。版本仅保留在当前连接中。</summary>
public sealed class PlatformCloud
{
    private readonly HolaClient api;
    private readonly Dictionary<string, string> versions = new(StringComparer.Ordinal);
    internal PlatformCloud(HolaClient api) => this.api = api;

    /// <summary>列出存档摘要，兼容原有超过 4 槽的账号。不会把未读取的内容标为可覆盖。</summary>
    public async Task<IReadOnlyList<CloudSlot>> ListAsync(CancellationToken cancellationToken = default)
    {
        var result = await api.ReadAsync<CloudSlot[]>(HttpMethod.Get, CloudPath, cancellationToken).ConfigureAwait(false);
        var slots = new HashSet<string>();
        if (result.Length > 16 || result.Any(row => row is null || !ValidKey(row.Slot) || !slots.Add(row.Slot)
                || !PlatformProfile.ValidId(row.Version) || row.Size is < 0 or > MaxBytes || !ValidTime(row.UpdatedUtc)))
            throw Invalid();
        return result;
    }

    private string Version(string slot)
    {
        lock (versions) return versions.GetValueOrDefault(slot, "");
    }

    private void Remember(string slot, string previous, string version)
    {
        // Don't replace a newer observation with a late reply or the receipt of an old operation.
        lock (versions)
            if (!versions.TryGetValue(slot, out var known) || known == previous) versions[slot] = version;
    }

    /// <summary>读取内容和版本。仅当站点明确确认缺档时返回 null。</summary>
    public async Task<CloudSave?> LoadAsync(string slot, CancellationToken cancellationToken = default)
    {
        var path = CloudPath + "/" + Key(slot);
        var previous = Version(slot);
        CloudSave row;
        try
        {
            row = await api.ReadAsync<CloudSave>(HttpMethod.Get, path, cancellationToken).ConfigureAwait(false);
        }
        catch (HolaApiException ex) when (ex is { StatusCode: HttpStatusCode.NotFound, Code: "cloud_save_not_found" })
        {
            return null;
        }
        if (row.Slot != slot || !PlatformProfile.ValidId(row.Version) || row.Data is not { Length: <= MaxBytes }
                || !ValidTime(row.UpdatedUtc)) throw Invalid();
        Remember(slot, previous, row.Version);
        return row;
    }

    /// <summary>写入最多 1 MiB。省略版本沿用上次读取或保存的版本，空字符串仅创建。同号重试须传原版本。</summary>
    public Task<CloudReceipt> SaveAsync(string slot, byte[] data, string? expectedVersion = null,
        string? operationId = null, CancellationToken cancellationToken = default)
    {
        var path = CloudPath + "/" + Key(slot);
        ArgumentNullException.ThrowIfNull(data);
        if (data.Length > MaxBytes) throw new ArgumentOutOfRangeException(nameof(data));
        var previous = expectedVersion ?? Version(slot);
        if (previous != "" && !PlatformProfile.ValidId(previous))
            throw new ArgumentException("请传原存档版本，或用空字符串创建存档。", nameof(expectedVersion));
        return WriteOperation.RunAsync(Operation(operationId), async id =>
        {
            var row = await api.ReadAsync<CloudReceipt>(HttpMethod.Put, path, cancellationToken,
                HolaClient.JsonBody(new CloudWrite(id, previous, data))).ConfigureAwait(false);
            if (row.OperationId != id || row.Slot != slot || row.Size != data.Length || !ValidTime(row.UpdatedUtc)
                    || !PlatformProfile.ValidId(row.Version) || row.Version == previous) throw Invalid();
            Remember(slot, previous, row.Version);
            return row;
        });
    }
}

/// <summary>当前账号在本应用的成就。</summary>
public sealed class PlatformAchievements
{
    private readonly HolaClient api;
    internal PlatformAchievements(HolaClient api) => this.api = api;

    /// <summary>列出最多 128 项成就进度。</summary>
    public async Task<IReadOnlyList<Achievement>> ListAsync(CancellationToken cancellationToken = default)
    {
        var result = await api.ReadAsync<Achievement[]>(HttpMethod.Get, AchievementsPath, cancellationToken)
            .ConfigureAwait(false);
        var keys = new HashSet<string>();
        if (result.Length > 128 || result.Any(row => row is null || !ValidKey(row.Key) || !keys.Add(row.Key)
                || row.Target is < 1 or > MaxValue || row.Progress < 0 || row.Progress > row.Target || !ValidTime(row.UpdatedUtc)))
            throw Invalid();
        return result;
    }

    /// <summary>上报累计进度。首次确定目标，后续只能提升进度。</summary>
    public Task<AchievementReceipt> ReportAsync(string key, int progress, int target, string? operationId = null,
        CancellationToken cancellationToken = default)
    {
        var path = AchievementsPath + "/" + Key(key);
        if (target is < 1 or > MaxValue) throw new ArgumentOutOfRangeException(nameof(target));
        if (progress < 0 || progress > target) throw new ArgumentOutOfRangeException(nameof(progress));
        return WriteOperation.RunAsync(Operation(operationId), async id =>
        {
            var row = await api.ReadAsync<AchievementReceipt>(HttpMethod.Put, path, cancellationToken,
                HolaClient.JsonBody(new AchievementWrite(id, progress, target))).ConfigureAwait(false);
            if (row.OperationId != id || row.Key != key || row.Target != target || row.Progress < progress
                    || row.Progress > target || !ValidTime(row.UpdatedUtc)) throw Invalid();
            return row;
        });
    }

    /// <summary>完成成就。已有进度时请提供最初的目标。</summary>
    public Task<AchievementReceipt> UnlockAsync(string key, int target = 1, string? operationId = null,
        CancellationToken cancellationToken = default) =>
        ReportAsync(key, target, target, operationId, cancellationToken);
}

/// <summary>本应用的全期和月度排行榜。</summary>
public sealed class PlatformLeaderboards
{
    private readonly HolaClient api;
    internal PlatformLeaderboards(HolaClient api) => this.api = api;

    private static bool Month(string value) => value is { Length: 7 } && DateTime.TryParseExact(value, "yyyy-MM",
        CultureInfo.InvariantCulture, DateTimeStyles.None, out _);

    /// <summary>查询全站或好友榜。赛季为 all 或 UTC 自然月 YYYY-MM，最多返回 100 条。</summary>
    public async Task<Leaderboard> GetAsync(string board, string audience = "global", string season = "all",
        int limit = 20, CancellationToken cancellationToken = default)
    {
        if (audience is not ("global" or "friends")) throw new ArgumentException("范围为 global 或 friends。", nameof(audience));
        if (season != "all" && !Month(season)) throw new ArgumentException("赛季为 all 或 YYYY-MM。", nameof(season));
        if (limit is < 1 or > 100) throw new ArgumentOutOfRangeException(nameof(limit));
        var path = BoardsPath + "/" + Key(board) + HolaClient.Query(("audience", audience), ("season", season), ("limit", limit));
        var result = await api.ReadAsync<Leaderboard>(HttpMethod.Get, path, cancellationToken).ConfigureAwait(false);
        if (result.Board != board || result.Audience != audience || result.Season != season
                || result.Entries is null || result.Entries.Count > limit) throw Invalid();
        int rank = 0, previous = MaxValue;
        bool seenMe = false;
        foreach (var row in result.Entries)
        {
            if (row is null || row.Rank != ++rank || row.Score < 0 || row.Score > previous
                    || string.IsNullOrWhiteSpace(row.Name) || (seenMe && row.IsMe)) throw Invalid();
            previous = row.Score;
            seenMe |= row.IsMe;
        }
        return result;
    }

    /// <summary>同时提交到全期和当月榜，保留最高分。</summary>
    public Task<ScoreReceipt> SubmitAsync(string board, int score, string? operationId = null,
        CancellationToken cancellationToken = default)
    {
        var path = BoardsPath + "/" + Key(board);
        if (score is < 0 or > MaxValue) throw new ArgumentOutOfRangeException(nameof(score));
        return WriteOperation.RunAsync(Operation(operationId), async id =>
        {
            var row = await api.ReadAsync<ScoreReceipt>(HttpMethod.Post, path, cancellationToken,
                HolaClient.JsonBody(new ScoreWrite(id, score))).ConfigureAwait(false);
            if (row.OperationId != id || row.Board != board || row.Score != score || row.SeasonBestScore < score
                    || row.BestScore < row.SeasonBestScore || row.BestScore > MaxValue || !Month(row.Season)) throw Invalid();
            return row;
        });
    }
}
