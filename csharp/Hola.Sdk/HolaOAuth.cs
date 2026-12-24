using System.Diagnostics;
using System.Net;
using System.Text.Json;

namespace Hola.Sdk;

/// <summary>应用授权可见的本人资料。</summary>
/// <param name="Id">站点账号标识。</param>
/// <param name="Name">当前名称。</param>
public sealed record HolaIdentity(string Id, string Name);

/// <summary>应用授权或桌面请求失败。仅包含固定错误码和提示。</summary>
public sealed class HolaOAuthException : Exception
{
    internal const string ShareUnknown = "share_outcome_unknown";
    internal const string StoreUnknown = "store_outcome_unknown";
    /// <summary>如 access_denied、insufficient_scope、invalid_grant、login_required 或 invalid_response。</summary>
    public string Code { get; }

    /// <summary>收到明确限流通知时需等待的时间。SDK 不会自动重放授权请求。</summary>
    public TimeSpan? RetryAfter { get; }

    internal HolaOAuthException(string code, TimeSpan? retryAfter = null) : base(code switch
    {
        ShareUnknown => "share_outcome_unknown 无法确认分享结果，消息可能已送达。请先核对聊天记录，不要自动重发。",
        StoreUnknown => "store_outcome_unknown 内购结果未确认，请按原购买操作编号查单，不要自动重发。",
        "store_conflict" => "store_conflict 请核对原订单和最新商品信息。",
        "store_unavailable" => "store_unavailable 暂时无法使用此应用的内购服务。",
        _ => $"Hola OAuth: {code}"
    }) =>
        (Code, RetryAfter) = (code, retryAfter);
}

/// <summary>桌面应用的浏览器登录入口。无需客户端密钥，不保存账号密码或令牌文件。</summary>
public sealed class HolaOAuth
{
    private readonly Uri site;
    private readonly string clientId;
    private readonly Func<Uri, CancellationToken, Task>? openBrowser;
    private readonly TimeSpan? timeout;
    private readonly int maxReadRetries;

    /// <summary>为已获准接入的应用创建登录入口，可重复使用。</summary>
    /// <param name="baseUrl">显式指定站点根地址，与 HolaClient 相同。</param>
    /// <param name="clientId">站点分配的应用编号。</param>
    /// <param name="openBrowser">可选的浏览器启动函数，默认打开系统浏览器。请勿记录授权地址。</param>
    /// <param name="timeout">单次请求超时，默认 100 秒。</param>
    /// <param name="maxReadRetries">只读资源的额外尝试次数，0～3，默认 0。授权请求不会自动重试。</param>
    public HolaOAuth(string baseUrl, string clientId, Func<Uri, CancellationToken, Task>? openBrowser = null,
        TimeSpan? timeout = null, int maxReadRetries = 0)
    {
        site = HolaClient.SiteRoot(baseUrl);
        if (clientId is not { Length: > 0 and <= 64 } || !char.IsAsciiLetterLower(clientId[0]) ||
            !clientId.All(c => char.IsAsciiLetterLower(c) || char.IsAsciiDigit(c) || c == '-'))
            throw new ArgumentException("应用编号无效。", nameof(clientId));
        this.clientId = clientId;
        this.openBrowser = openBrowser;
        this.timeout = timeout;
        this.maxReadRetries = HolaClient.ValidateReadRetries(maxReadRetries);
    }

    private static readonly string[] AllowedScopes = ["profile", "wallet.read", "cloud.save", "achievements", "leaderboards"];

    internal static string Scope(IEnumerable<string>? scopes)
    {
        string[] requested = scopes?.Take(AllowedScopes.Length + 1).ToArray() ?? ["profile"];
        if (!requested.Contains("profile") || requested.Except(AllowedScopes).Any() ||
            requested.Distinct().Count() != requested.Length)
            throw new ArgumentException("必须包含 profile，不能包含未知或重复权限。", nameof(scopes));

        return string.Join(' ', AllowedScopes.Intersect(requested));
    }

    /// <summary>打开浏览器，核对本机回调后兑换一次性授权码。最多等待三分钟，返回的应用由调用方释放。</summary>
    /// <param name="scopes">默认只请求 profile。需要查询余额时另加 wallet.read。</param>
    /// <param name="cancellationToken">取消等待或网络请求。已在网站确认的授权仍须显式撤销。</param>
    public async Task<HolaApp> LoginAsync(IEnumerable<string>? scopes = null, CancellationToken cancellationToken = default)
    {
        var scope = Scope(scopes);
        var http = HolaClient.CreateHttp(site, timeout);
        try
        {
            http.MaxResponseContentBufferSize = 64 * 1024;
            var flow = await OAuthCallback.ReceiveAsync(site, clientId, scope, openBrowser, cancellationToken)
                .ConfigureAwait(false);
            var session = await OAuthSession.CreateAsync(http, clientId, scope, flow, cancellationToken)
                .ConfigureAwait(false);
            return new HolaApp(new HolaClient(http, session) { MaxReadRetries = maxReadRetries });
        }
        catch
        {
            http.Dispose();
            throw;
        }
    }
}

internal sealed class OAuthSession
{
    internal const string ProfilePath = "oauth/me";
    private readonly string clientId;
    private readonly string scope;
    private readonly string userId;
    private readonly string revision;
    private readonly HashSet<string> granted;
    private readonly SemaphoreSlim gate = new(1, 1);
    private readonly object readLock = new();
    private int readers;
    private TaskCompletionSource? drained;
    private volatile Credentials? current;
    private volatile string? revokeOnly;
    private volatile bool disposed;
    internal string Revision => revision;
    internal IDisposable? Desktop { private get; set; }
    private long throttledAt;
    private TimeSpan cooldown;

    private sealed class Credentials(string access, string refresh, long started, int seconds, string id, string revision)
    {
        internal readonly string Access = access;
        internal readonly string Refresh = refresh;
        internal readonly string UserId = id;
        internal readonly string Revision = revision;
        internal bool NeedsRenewal => Stopwatch.GetElapsedTime(started).TotalSeconds >= seconds - Math.Min(60, seconds / 10d);
    }

    private OAuthSession(string clientId, string scope, Credentials grant)
    {
        this.clientId = clientId;
        this.scope = scope;
        granted = new(scope.Split(' '), StringComparer.Ordinal);
        userId = grant.UserId;
        revision = grant.Revision;
        current = grant;
    }

    internal static async Task<OAuthSession> CreateAsync(HttpClient http, string clientId, string scope,
        (string Code, string Redirect, string Verifier) flow, CancellationToken ct)
    {
        var grant = await ExchangeAsync(http, scope, new()
        {
            ["client_id"] = clientId, ["grant_type"] = "authorization_code", ["code"] = flow.Code,
            ["redirect_uri"] = flow.Redirect, ["code_verifier"] = flow.Verifier
        }, ct).ConfigureAwait(false);
        return new(clientId, scope, grant);
    }

    internal void Forget()
    {
        disposed = true;
        Desktop?.Dispose();
        current = null;
        revokeOnly = null;
    }

    private void Store(Credentials? grant, string? pendingRevoke = null)
    {
        current = grant;
        revokeOnly = pendingRevoke;
        if (!disposed) return;
        Forget();
        throw new ObjectDisposedException(nameof(HolaClient));
    }

    // A rotation invalidates the previous access token immediately. Keep ordinary reads
    // concurrent, but stop admitting new ones while the last old-generation reads finish.
    private Task DrainAsync(CancellationToken ct)
    {
        lock (readLock)
        {
            if (readers == 0) return Task.CompletedTask;
            drained ??= new(TaskCreationOptions.RunContinuationsAsynchronously);
            return drained.Task.WaitAsync(ct);
        }
    }

    internal void EndRead()
    {
        // Never take gate here: a pending rotation holds it while waiting for this signal.
        lock (readLock)
        {
            if (--readers != 0) return;
            drained?.SetResult();
            drained = null;
        }
    }

    private void CheckCooldown()
    {
        var wait = cooldown - Stopwatch.GetElapsedTime(throttledAt);
        if (wait > TimeSpan.Zero) throw new HolaOAuthException("rate_limited", wait);
    }

    internal async Task<string> BeginReadAsync(HttpClient http, HttpMethod verb, string path, CancellationToken ct)
    {
        var required = verb == HttpMethod.Get && path == ProfilePath ? "profile"
            : verb == HttpMethod.Get && path == "api/fruit/balance" ? "wallet.read"
            : PlatformData.RequiredScope(verb, path);
        if (required is null || !granted.Contains(required))
            throw new HolaOAuthException("insufficient_scope");
        await gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            ObjectDisposedException.ThrowIf(disposed, this);
            var grant = current ?? throw new HolaOAuthException("login_required");
            if (grant.NeedsRenewal) grant = await RenewAsync(http, grant, ct).ConfigureAwait(false);
            lock (readLock) readers++;
            return grant.Access;
        }
        finally { gate.Release(); }
    }

    private async Task<Credentials> RenewAsync(HttpClient http, Credentials grant, CancellationToken ct)
    {
        CheckCooldown();
        await DrainAsync(ct).ConfigureAwait(false);
        ct.ThrowIfCancellationRequested();
        // A lost rotation response is ambiguous. Invalidate before sending, so
        // waiting callers can never replay a possibly consumed credential.
        Store(null);
        Credentials next;
        try
        {
            next = await ExchangeAsync(http, scope, new()
            {
                ["client_id"] = clientId, ["grant_type"] = "refresh_token", ["refresh_token"] = grant.Refresh
            }, ct).ConfigureAwait(false);
        }
        catch (HolaOAuthException ex) when (ex is { Code: "rate_limited", RetryAfter: { } delay })
        {
            throttledAt = Stopwatch.GetTimestamp();
            cooldown = delay;
            Store(grant);
            throw;
        }
        if (next.UserId != userId || next.Revision != revision ||
            next.Refresh == grant.Refresh || next.Access == grant.Access)
            throw new HolaOAuthException("invalid_response");
        Store(next);
        return next;
    }

    internal async Task RevokeAsync(HttpClient http, CancellationToken ct)
    {
        Desktop?.Dispose();
        await gate.WaitAsync(ct).ConfigureAwait(false);
        try
        {
            ObjectDisposedException.ThrowIf(disposed, this);
            var refresh = revokeOnly ?? current?.Refresh ?? throw new HolaOAuthException("login_required");
            if (revokeOnly != null) CheckCooldown();
            ct.ThrowIfCancellationRequested();
            Store(null);
            using var body = new FormUrlEncodedContent(new Dictionary<string, string>
            {
                ["client_id"] = clientId, ["token"] = refresh
            });
            try
            {
                using var response = await PostAsync(http, "oauth/revoke", body, ct).ConfigureAwait(false);
                if ((await response.Content.ReadAsByteArrayAsync(ct).ConfigureAwait(false)).Length != 0)
                    throw new HolaOAuthException("unconfirmed");
            }
            catch (HolaOAuthException ex) when (ex is { Code: "rate_limited", RetryAfter: { } delay })
            {
                // Only retrying this explicit revocation is permitted. Never resume reads.
                throttledAt = Stopwatch.GetTimestamp();
                cooldown = delay;
                Store(null, refresh);
                throw;
            }
        }
        finally { gate.Release(); }
    }

    internal async Task<HolaIdentity> IdentityAsync(HttpResponseMessage response, CancellationToken ct)
    {
        using var doc = await ReadAsync(response, ct).ConfigureAwait(false);
        var root = doc.RootElement;
        var name = Text(root, "name");
        if (!PlatformProfile.Matches(Text(root, "id"), name, userId))
            throw new HolaOAuthException("invalid_response");
        return new(userId, name);
    }

    internal static bool IsSecret(string? value, string prefix) =>
        value is { Length: > 4 } && value.StartsWith(prefix, StringComparison.Ordinal) &&
        PlatformLoginProof.ValidSecret(value);

    private static async Task<Credentials> ExchangeAsync(HttpClient http, string scope,
        Dictionary<string, string> form, CancellationToken ct)
    {
        using var body = new FormUrlEncodedContent(form);
        var started = Stopwatch.GetTimestamp();
        using var response = await PostAsync(http, "oauth/token", body, ct).ConfigureAwait(false);
        using var doc = await ReadAsync(response, ct).ConfigureAwait(false);
        var root = doc.RootElement;
        var access = Text(root, "access_token");
        var refresh = Text(root, "refresh_token");
        var revision = Text(root, "revision");
        var id = Text(root, "user_id");
        if (Text(root, "token_type") != "Bearer" || Text(root, "scope") != scope ||
            !IsSecret(access, "haa_") || !IsSecret(refresh, "har_") ||
            !PlatformLoginProof.ValidId(revision) || string.IsNullOrWhiteSpace(id) ||
            !root.TryGetProperty("expires_in", out var expires) || expires.ValueKind != JsonValueKind.Number ||
            !expires.TryGetInt32(out var seconds) || seconds is <= 0 or > 1800)
            throw new HolaOAuthException("invalid_response");
        return new(access!, refresh!, started, seconds, id, revision);
    }

    private static async Task<HttpResponseMessage> PostAsync(HttpClient http, string path, HttpContent body, CancellationToken ct)
    {
        HttpResponseMessage response;
        try { response = await http.PostAsync(path, body, ct).ConfigureAwait(false); }
        catch (HttpRequestException) { throw new HolaOAuthException("unconfirmed"); }
        if (response.StatusCode == HttpStatusCode.OK) return response;
        using (response)
        {
            using var doc = await ReadAsync(response, ct).ConfigureAwait(false);
            if (response.StatusCode == HttpStatusCode.TooManyRequests && Text(doc.RootElement, "code") == "rate_limited" &&
                (!doc.RootElement.TryGetProperty("submitted", out var submitted) || submitted.ValueKind == JsonValueKind.False))
            {
                var delay = response.Headers.RetryAfter?.Delta;
                throw new HolaOAuthException("rate_limited", delay > TimeSpan.Zero ? delay : TimeSpan.FromSeconds(1));
            }
            var code = Text(doc.RootElement, "error");
            throw new HolaOAuthException(code is "invalid_grant" or "invalid_client" or "invalid_request" or
                "invalid_scope" or "unauthorized_client" or "unsupported_grant_type" ? code : "unconfirmed");
        }
    }

    private static string? Text(JsonElement root, string name)
    {
        try { return root.TryGetProperty(name, out var item) && item.ValueKind == JsonValueKind.String ? item.GetString() : null; }
        catch (InvalidOperationException) { throw new HolaOAuthException("invalid_response"); }
    }

    internal static async Task<JsonDocument> ReadAsync(HttpResponseMessage response, CancellationToken ct,
        bool array = false, int maxBytes = 64 * 1024)
    {
        if (!string.Equals(response.Content.Headers.ContentType?.MediaType, "application/json", StringComparison.OrdinalIgnoreCase))
            throw new HolaOAuthException("invalid_response");
        var bytes = await response.Content.ReadAsByteArrayAsync(ct).ConfigureAwait(false);
        if (bytes.Length > maxBytes) throw new HolaOAuthException("invalid_response");
        JsonDocument? doc = null;
        try
        {
            doc = JsonDocument.Parse(bytes);
            if (doc.RootElement.ValueKind == (array ? JsonValueKind.Array : JsonValueKind.Object) &&
                UniqueFields(doc.RootElement)) return doc;
        }
        catch (Exception ex) when (ex is JsonException or InvalidOperationException) { }
        doc?.Dispose();
        throw new HolaOAuthException("invalid_response");
    }

    private static bool UniqueFields(JsonElement element)
    {
        if (element.ValueKind == JsonValueKind.Array)
            return element.EnumerateArray().All(UniqueFields);
        if (element.ValueKind != JsonValueKind.Object) return true;
        var fields = new HashSet<string>(StringComparer.Ordinal);
        return element.EnumerateObject().All(p => fields.Add(p.Name) && UniqueFields(p.Value));
    }
}
