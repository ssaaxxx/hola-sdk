using System.Globalization;
using System.Net;
using System.Text.Encodings.Web;
using System.Text.Json;
using System.Text.Json.Serialization;
using static Hola.Sdk.PlatformData;

namespace Hola.Sdk;

/// <summary>按应用和账号去重的共享空间操作回执。</summary>
public sealed record SharedReceipt(string OperationId, string Id, string Version, bool? Liked);

/// <summary>列表可省略正文。需要完整内容时按编号调用 GetAsync。</summary>
public sealed record SharedEntry(string Id, string Version, string Collection, string Scene, string Key,
    string Visibility, string Name, [property: JsonRequired] bool Mine, int Size, DateTimeOffset UpdatedUtc,
    DateTimeOffset? ExpiresUtc, [property: JsonRequired] int Likes, [property: JsonRequired] bool Liked, JsonElement? Data);

/// <summary>当前可见的一页。RefreshAfter 是建议的最短刷新间隔，SDK 不在后台轮询。</summary>
public sealed record SharedPage(IReadOnlyList<SharedEntry> Items, [property: JsonRequired] string? Next)
{
    /// <summary>同一场景建议至少间隔一分钟再刷新。</summary>
    [JsonIgnore] public TimeSpan RefreshAfter { get; } = TimeSpan.FromSeconds(Random.Shared.Next(60, 76));
}

internal sealed record SharedQuery(string Mode, string? Collection, string? Scene, string Audience, string? After,
    int Limit, string? Id = null, string[]? Known = null);
internal sealed record SharedSave(string OperationId, string Collection, string Scene, string Key, JsonElement Data,
    string Visibility, int Days, string ExpectedVersion);
internal sealed record SharedDelete(string OperationId, string Id, string ExpectedVersion);
internal sealed record SharedLike(string OperationId, string Id, string ExpectedVersion, bool Liked);

/// <summary>按应用和账号隔离的 JSON 数据。每次读取都向站点核对当前权限和版本。</summary>
public sealed class PlatformShared
{
    private const string Path = "api/platform/shared/";
    private static readonly PlatformJson Compact = new(new JsonSerializerOptions
    {
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping, PropertyNamingPolicy = JsonNamingPolicy.CamelCase
    });
    private readonly HolaClient api;
    private readonly object gate = new();
    private readonly Dictionary<SharedQuery, Lazy<Task<SharedPage>>> pending = new();
    private readonly Dictionary<SharedQuery, Dictionary<string, JsonElement>> cache = new();
    private long resume;

    internal PlatformShared(HolaClient api) => this.api = api;

    private static string Id(string value) => PlatformProfile.ValidId(value) ? value :
        throw new ArgumentException("请检查共享条目编号或版本。");

    private static bool Cursor(string? value) => long.TryParse(value, NumberStyles.None,
        CultureInfo.InvariantCulture, out var n) && n > 0;

    private Task<SharedReceipt> WriteAsync(string action, string? operationId, string? itemId, string version,
        bool? liked, Func<string, HttpContent> content, CancellationToken cancellationToken) =>
        WriteOperation.RunAsync(Operation(operationId), async id =>
        {
            var row = await api.ReadAsync<SharedReceipt>(HttpMethod.Post, Path + action, cancellationToken,
                content(id)).ConfigureAwait(false);
            if (row.OperationId != id || !PlatformProfile.ValidId(row.Id) || !PlatformProfile.ValidId(row.Version)
                || row.Liked != liked || (itemId == null ? row.Version == version : row.Id != itemId || row.Version != version))
                throw Invalid();
            lock (gate)
            {
                cache.Clear();
                pending.Clear();
            }
            return row;
        });

    /// <summary>空版本仅创建。更新需传原版本。days 为 0 时使用长期名额。</summary>
    public Task<SharedReceipt> SaveAsync(string collection, string scene, string key, JsonElement data,
        string visibility = "private", int days = 7, string expectedVersion = "", string? operationId = null,
        CancellationToken cancellationToken = default)
    {
        Key(collection);
        Key(scene);
        Key(key);
        if (data.ValueKind != JsonValueKind.Object || days is < 0 or > 30 ||
            visibility is not ("private" or "friends" or "public") ||
            expectedVersion != "" && !PlatformProfile.ValidId(expectedVersion))
            throw new ArgumentException("请检查 JSON 对象、期限、可见范围和原版本。");
        if (JsonSerializer.SerializeToUtf8Bytes(data, Compact.JsonElement).Length > (days == 0 ? 262144 : 8192))
            throw new ArgumentOutOfRangeException(nameof(data));
        return WriteAsync("save", operationId, null, expectedVersion, null, id =>
        {
            var body = new SharedSave(id, collection, scene, key, data, visibility, days, expectedVersion);
            var content = new ByteArrayContent(JsonSerializer.SerializeToUtf8Bytes(body, Compact.SharedSave));
            content.Headers.ContentType = new("application/json");
            return content;
        }, cancellationToken);
    }

    /// <summary>按原版本撤回本人条目。</summary>
    public Task<SharedReceipt> DeleteAsync(string itemId, string expectedVersion, string? operationId = null,
        CancellationToken cancellationToken = default) =>
        WriteAsync("delete", operationId, Id(itemId), Id(expectedVersion), null,
            id => HolaClient.JsonBody(new SharedDelete(id, itemId, expectedVersion)), cancellationToken);

    /// <summary>对可见的他人条目点赞或取消点赞。</summary>
    public Task<SharedReceipt> LikeAsync(string itemId, string expectedVersion, bool liked = true, string? operationId = null,
        CancellationToken cancellationToken = default) =>
        WriteAsync("like", operationId, Id(itemId), Id(expectedVersion), liked,
            id => HolaClient.JsonBody(new SharedLike(id, itemId, expectedVersion, liked)), cancellationToken);

    /// <summary>按创建顺序从新到旧读取好友、公开或两者的场景条目。</summary>
    public Task<SharedPage> ListAsync(string collection, string scene, string audience = "friends", string? after = null,
        int limit = 20, CancellationToken cancellationToken = default) =>
        QueryAsync(new("list", Key(collection), Key(scene), audience, after, limit), cancellationToken);

    /// <summary>取一组定期轮换的场景条目，优先好友，兼顾不同作者。</summary>
    public Task<SharedPage> SampleAsync(string collection, string scene, string audience = "friends", int limit = 10,
        CancellationToken cancellationToken = default) =>
        QueryAsync(new("sample", Key(collection), Key(scene), audience, null, limit), cancellationToken);

    /// <summary>查询本人条目，包括私密条目。</summary>
    public Task<SharedPage> MineAsync(string? collection = null, string? scene = null, string? after = null,
        int limit = 20, CancellationToken cancellationToken = default) =>
        QueryAsync(new("mine", collection, scene, "friends", after, limit), cancellationToken);

    /// <summary>查询本人获得点赞的条目及计数。</summary>
    public Task<SharedPage> FeedbackAsync(string? collection = null, string? scene = null, string? after = null,
        int limit = 20, CancellationToken cancellationToken = default) =>
        QueryAsync(new("feedback", collection, scene, "friends", after, limit), cancellationToken);

    /// <summary>获取当前仍可见的完整内容。撤回、过期或不可见时返回 HTTP 404。</summary>
    public async Task<SharedEntry> GetAsync(string itemId, CancellationToken cancellationToken = default) =>
        (await QueryAsync(new("get", null, null, "friends", null, 1, Id(itemId)), cancellationToken)
            .ConfigureAwait(false)).Items[0];

    private Task<SharedPage> QueryAsync(SharedQuery query, CancellationToken token)
    {
        if (query.Limit is < 1 or > 20 || query.After != null && !Cursor(query.After) ||
            query.Audience is not ("friends" or "public" or "all") ||
            query.Collection != null && !ValidKey(query.Collection) || query.Scene != null && !ValidKey(query.Scene))
            throw new ArgumentException("请检查集合、场景、共享范围、条数和分页位置。");
        token.ThrowIfCancellationRequested();
        Lazy<Task<SharedPage>>? work;
        lock (gate)
        {
            if (Environment.TickCount64 < resume) throw new HolaPlatformException("rate_limited");
            if (!pending.TryGetValue(query, out work))
            {
                var known = cache.GetValueOrDefault(query) ?? new();
                work = new(() => FetchAsync(query, known, work!, token));
                pending[query] = work;
            }
        }
        return work.Value.WaitAsync(token);
    }

    private async Task<SharedPage> FetchAsync(SharedQuery query, Dictionary<string, JsonElement> known,
        Lazy<Task<SharedPage>> work, CancellationToken token)
    {
        try
        {
            var page = await api.ReadAsync<SharedPage>(HttpMethod.Post, Path + "query", token,
                HolaClient.JsonBody(query with { Known = known.Keys.ToArray() })).ConfigureAwait(false);
            if (page.Items == null || page.Items.Count > query.Limit ||
                query.Id != null && page.Items.Count != 1 || page.Next != null &&
                (!Cursor(page.Next) || page.Next == query.After || page.Items.Count == 0 || query.Mode is "get" or "sample"))
                throw Invalid();
            var fresh = new Dictionary<string, JsonElement>();
            var seen = new HashSet<string>();
            var rows = new List<SharedEntry>();
            foreach (var row in page.Items)
            {
                if (row == null || !PlatformProfile.ValidId(row.Id) || !seen.Add(row.Id) ||
                    !PlatformProfile.ValidId(row.Version) || !ValidKey(row.Key) || !ValidKey(row.Collection) ||
                    !ValidKey(row.Scene) || row.Size is < 2 or > 262144 || row.Name == null || row.Likes < 0 ||
                    !ValidTime(row.UpdatedUtc) || row.ExpiresUtc is { } expiry && !ValidTime(expiry) ||
                    row.Visibility is not ("friends" or "public" or "private") ||
                    query.Id != null && query.Id != row.Id || query.Scene != null && query.Scene != row.Scene ||
                    query.Collection != null && query.Collection != row.Collection ||
                    query.Mode != "get" && row.Mine != (query.Mode is "mine" or "feedback") ||
                    query.Mode is "list" or "sample" && (row.Visibility == "private" ||
                        query.Audience != "all" && row.Visibility != query.Audience)) throw Invalid();
                var key = row.Id + row.Version;
                var data = row.Data;
                if (data == null && known.TryGetValue(key, out var hit)) data = hit;
                if (data is { } value)
                {
                    if (value.ValueKind != JsonValueKind.Object) throw Invalid();
                    fresh[key] = value;
                }
                else if (query.Id != null) throw Invalid();
                rows.Add(row with { Data = data });
            }
            lock (gate)
            {
                if (pending.GetValueOrDefault(query) == work)
                {
                    cache[query] = fresh;
                    if (cache.Count > 8) cache.Remove(cache.Keys.First());
                }
            }
            return page with { Items = rows.AsReadOnly() };
        }
        catch (HolaApiException error) when (error.StatusCode == HttpStatusCode.TooManyRequests)
        {
            lock (gate) resume = Environment.TickCount64 + (long)(error.RetryAfter ?? TimeSpan.FromMinutes(1)).TotalMilliseconds;
            throw;
        }
        finally
        {
            lock (gate)
                if (pending.GetValueOrDefault(query) == work) pending.Remove(query);
        }
    }
}
