using System.Diagnostics;
using System.Text.Json;

namespace Hola.Sdk;

/// <summary>应用授权可见的本人资料。</summary>
/// <param name="Id">站点账号标识。</param>
/// <param name="Name">当前名称。</param>
public sealed record HolaIdentity(string Id, string Name);

/// <summary>应用授权或桌面请求失败。仅包含固定错误码和提示。</summary>
public sealed class HolaPlatformException : Exception
{
    internal const string ShareUnknown = "share_outcome_unknown";
    internal const string StoreUnknown = "store_outcome_unknown";
    /// <summary>如 access_denied、insufficient_scope、invalid_grant、login_required 或 invalid_response。</summary>
    public string Code { get; }

    internal HolaPlatformException(string code) : base(code switch
    {
        ShareUnknown => "share_outcome_unknown 无法确认分享结果，消息可能已送达。请先核对聊天记录，不要自动重发。",
        StoreUnknown => "store_outcome_unknown 内购结果未确认，请按原购买操作编号查单，不要自动重发。",
        "store_conflict" => "store_conflict 请核对原订单和最新商品信息。",
        "dlc_unavailable" => "dlc_unavailable 暂时无法核对 DLC，请稍后重试。",
        "store_unavailable" => "store_unavailable 暂时无法使用此应用的内购服务。",
        _ => $"Hola Platform: {code}"
    }) =>
        Code = code;
}

internal sealed record TicketRequest(string Challenge);

internal sealed class PlatformGrant
{
    private readonly long issued = Stopwatch.GetTimestamp();
    private readonly int lifetime;
    internal readonly string Token;
    internal readonly string Revision;
    internal readonly string Scope;
    internal readonly HolaIdentity User;
    internal bool NeedsRenewal => Stopwatch.GetElapsedTime(issued).TotalSeconds >= lifetime - 30;

    internal PlatformGrant(JsonElement reply, string clientId, PlatformGrant? previous)
    {
        var token = reply.GetProperty("accessToken").GetString();
        var revision = reply.GetProperty("revision").GetString();
        var userId = reply.GetProperty("userId").GetString();
        var name = reply.GetProperty("name").GetString();
        var scope = reply.GetProperty("scope").GetString();
        if (reply.EnumerateObject().Count() != 7 || !PlatformProfile.ValidId(revision) ||
            token is not { Length: > 4 and <= 2048 } || !token.StartsWith("hps_", StringComparison.Ordinal) ||
            !token.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_') ||
            string.IsNullOrWhiteSpace(userId) || string.IsNullOrWhiteSpace(name) || scope == null ||
            !reply.GetProperty("expiresIn").TryGetInt32(out lifetime) || lifetime is <= 0 or > 300 ||
            !ValidScope(scope, clientId) || previous != null && (previous.User.Id != userId ||
                previous.Revision != revision || previous.Scope != scope || previous.Token == token))
            throw new HolaPlatformException("invalid_response");
        Token = token;
        Revision = revision;
        Scope = scope;
        User = new(userId, name);
    }

    private static bool ValidScope(string scope, string clientId)
    {
        if (clientId == "hola-train") return scope == "profile train.save";
        var scopes = scope.Split(' ');
        return scopes.Contains("profile") && scopes.Distinct().Count() == scopes.Length &&
            (!scopes.Contains("shared.public") || scopes.Contains("shared")) &&
            scopes.All(s => s is "profile" or "cloud.save" or "achievements" or "leaderboards" or "friends" or "shared" or "shared.public");
    }
}

internal sealed class PlatformSession(PlatformPipe pipe, string clientId, PlatformGrant grant)
{
    internal const string ProfilePath = "api/platform/me";
    internal const string TicketPath = "api/platform/tickets";
    internal const string TrainCommands = "/api/games/train/commands";
    private readonly HashSet<string> granted = new(grant.Scope.Split(' '), StringComparer.Ordinal);
    private readonly SemaphoreSlim gate = new(1, 1);
    private volatile PlatformGrant? current = grant;
    private volatile HolaIdentity user = grant.User;
    internal HolaIdentity User => user;
    internal string ClientId => clientId;

    internal void Forget()
    {
        pipe.Dispose();
        current = null;
    }

    internal static bool TrainRoute(HttpMethod verb, string path) =>
        verb == HttpMethod.Post && path == TrainCommands || verb == HttpMethod.Get &&
        path is "/api/games/train/leaderboard?audience=friends&limit=20" or "/api/games/train/leaderboard?audience=global&limit=20";

    internal async Task<string> AccessAsync(HttpMethod verb, string path, CancellationToken ct)
    {
        var required = (verb == HttpMethod.Get && path == ProfilePath || verb == HttpMethod.Post && path == TicketPath) ? "profile"
            : clientId == "hola-train" && TrainRoute(verb, path) ? "train.save"
            : PlatformData.RequiredScope(verb, path);
        if (clientId == "hola-train" && required == "friends") required = "train.save";
        if (required is null || !granted.Contains(required))
            throw new HolaPlatformException("insufficient_scope");

        // Concurrent reads share one renewal. No command is retried on a failed renewal.
        await gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            var active = current;
            if (active is null || !pipe.Connected) throw new HolaPlatformException("desktop_disconnected");
            if (!active.NeedsRenewal) return active.Token;
            var next = await pipe.RenewAsync(clientId, active, ct).ConfigureAwait(false);
            if (Interlocked.CompareExchange(ref current, next, active) != active)
                throw new HolaPlatformException("desktop_disconnected");
            user = next.User;
            return next.Token;
        }
        finally { gate.Release(); }
    }

    internal async Task<HolaIdentity> IdentityAsync(HttpResponseMessage response, CancellationToken ct)
    {
        using var doc = await ReadAsync(response, ct).ConfigureAwait(false);
        var root = doc.RootElement;
        if (!root.TryGetProperty("name", out var name) || name.ValueKind != JsonValueKind.String ||
            !root.TryGetProperty("id", out var id) || id.ValueKind != JsonValueKind.String ||
            !PlatformProfile.Matches(id.GetString(), name.GetString(), user.Id))
            throw new HolaPlatformException("invalid_response");
        return user = new(user.Id, name.GetString()!);
    }

    internal static async Task<JsonDocument> ReadAsync(HttpResponseMessage response, CancellationToken ct,
        bool array = false, int maxBytes = 64 * 1024)
    {
        if (!string.Equals(response.Content.Headers.ContentType?.MediaType, "application/json", StringComparison.OrdinalIgnoreCase))
            throw new HolaPlatformException("invalid_response");
        var bytes = await response.Content.ReadAsByteArrayAsync(ct).ConfigureAwait(false);
        if (bytes.Length > maxBytes) throw new HolaPlatformException("invalid_response");
        JsonDocument? doc = null;
        try
        {
            doc = JsonDocument.Parse(bytes);
            if (doc.RootElement.ValueKind == (array ? JsonValueKind.Array : JsonValueKind.Object) &&
                UniqueFields(doc.RootElement)) return doc;
        }
        catch (Exception ex) when (ex is JsonException or InvalidOperationException) { }
        doc?.Dispose();
        throw new HolaPlatformException("invalid_response");
    }

    internal static bool UniqueFields(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Array)
            return element.EnumerateArray().All(UniqueFields);
        if (element.ValueKind != JsonValueKind.Object) return true;
        var fields = new HashSet<string>(StringComparer.Ordinal);
        return element.EnumerateObject().All(p => fields.Add(p.Name) && UniqueFields(p.Value));
    }
}
