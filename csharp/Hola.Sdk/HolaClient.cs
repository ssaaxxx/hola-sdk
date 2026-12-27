using System.Globalization;
using System.Net;
using System.Net.Http.Headers;
using System.Text.Json;
using System.Text.Json.Serialization.Metadata;

namespace Hola.Sdk;

public sealed partial class WalletClient
{
    /// <summary>仅查询果果余额，不加载近期流水。需要果果账户读取权限。</summary>
    public async Task<long> GetBalanceAsync(CancellationToken cancellationToken = default) =>
        (await GetAsync(includeTransactions: false, cancellationToken: cancellationToken).ConfigureAwait(false)).Balance;
}

public sealed partial class ConversationsClient
{
    /// <summary>查询未读总数，含授权范围内未开启免打扰的通知，与收件箱一致。</summary>
    public async Task<long> GetUnreadCountAsync(CancellationToken cancellationToken = default) =>
        (await GetUnreadAsync(cancellationToken).ConfigureAwait(false)).Unread;
}

public sealed partial class MessagesClient
{
    private static string JoinMessageIds(IEnumerable<string> messageIds)
    {
        ArgumentNullException.ThrowIfNull(messageIds);
        var ids = messageIds.Take(41).ToArray();
        if (ids.Length is < 1 or > 40 ||
            ids.Any(id => string.IsNullOrEmpty(id) || id.Contains(',') || id.Any(char.IsWhiteSpace)))
            throw new ArgumentException("请提供 1 至 40 个非空消息 ID，每项均不可包含逗号或空白。", nameof(messageIds));
        return string.Join(',', ids);
    }
}

// The generated models require Action. Reject out-of-range casts and check
// the version the caller reviewed before submitting an operation.
public sealed partial class FarmClient
{
    private static FarmCommand Validate(FarmCommand request)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (!Enum.IsDefined(request.Action))
            throw new ArgumentException("请明确指定农场操作 Action。", nameof(request));
        if (request.Version is null)
            throw new ArgumentException("请提供确认过的农场规则版本 Version。", nameof(request));
        return request;
    }
}

public sealed partial class FishingClient
{
    private static FishingCommand Validate(FishingCommand request)
    {
        ArgumentNullException.ThrowIfNull(request);
        if (!Enum.IsDefined(request.Action))
            throw new ArgumentException("请明确指定渔场操作 Action。", nameof(request));
        if (request.Action is FishingAction.Begin or FishingAction.UpgradeRod && request.Version is null)
            throw new ArgumentException("开始垂钓或升级鱼竿时，请提供确认过的渔场规则版本 Version。", nameof(request));
        return request;
    }
}

/// <summary>适用于一个站点和一份授权。可跨请求并发复用。</summary>
public sealed partial class HolaClient : IDisposable
{
    private readonly HttpClient http;
    private readonly string? token;
    private readonly PlatformSession? session;
    private readonly int maxReadRetries;
    private const int MaxRetryDelaySeconds = 30;

    /// <summary>GET 发生临时连接错误或收到 429、502、503、504 时的额外尝试次数，默认 0，最多 3 次。</summary>
    public int MaxReadRetries
    {
        get => maxReadRetries;
        init => maxReadRetries = ValidateReadRetries(value);
    }

    internal static int ValidateReadRetries(int value) => value is >= 0 and <= 3
        ? value : throw new ArgumentOutOfRangeException(nameof(MaxReadRetries));

    internal Uri BaseAddress => http.BaseAddress!;
    // Match Python's draft identity without letting Uri rewrite host case or explicit ports.
    internal string DraftSite { get; }

    /// <summary>创建个人令牌客户端，保留站点地址中的反向代理路径前缀。</summary>
    /// <param name="baseUrl">必须显式指定 HTTPS 站点根地址。本机回环地址允许 HTTP。</param>
    /// <param name="token">个人 API 令牌原文，省略 Bearer 前缀。</param>
    /// <param name="timeout">单次请求超时，默认 100 秒。长时间签到可使用更长时限或 Timeout.InfiniteTimeSpan。</param>
    public HolaClient(string baseUrl, string token, TimeSpan? timeout = null)
        : this(baseUrl, token, timeout, 0) { }

    internal HolaClient(string baseUrl, string token, TimeSpan? timeout, int maxReadRetries)
    {
        MaxReadRetries = maxReadRetries;
        var root = SiteRoot(baseUrl);
        DraftSite = baseUrl.TrimEnd('/');
        if (string.IsNullOrEmpty(token) || token.Any(c => !char.IsAsciiLetterOrDigit(c) && !"-._~+/=".Contains(c)))
            throw new ArgumentException("请传入个人 API 令牌原文。", nameof(token));
        this.token = token;
        http = CreateHttp(root, timeout);
    }

    internal HolaClient(HttpClient http, PlatformSession session)
    {
        this.http = http;
        this.session = session;
        DraftSite = BaseAddress.AbsoluteUri.TrimEnd('/');
    }

    internal static HttpClient CreateHttp(Uri root, TimeSpan? timeout) =>
        new(new SocketsHttpHandler
        {
            AllowAutoRedirect = false,
            UseCookies = false,
            PooledConnectionLifetime = TimeSpan.FromMinutes(5),
            AutomaticDecompression = DecompressionMethods.All
        })
        {
            BaseAddress = root,
            Timeout = timeout ?? TimeSpan.FromSeconds(100),
            MaxResponseContentBufferSize = 32 * 1024 * 1024
        };

    /// <inheritdoc/>
    public void Dispose()
    {
        http.Dispose();
        session?.Forget();
    }

    internal static Uri SiteRoot(string baseUrl)
    {
        if (string.IsNullOrWhiteSpace(baseUrl) || baseUrl.Any(c => char.IsControl(c) || char.IsWhiteSpace(c))
            || baseUrl.IndexOfAny(['?', '#', '\\']) >= 0 || !Uri.TryCreate(baseUrl, UriKind.Absolute, out var url)
            || !baseUrl.StartsWith(url.Scheme + "://", StringComparison.OrdinalIgnoreCase)
            || url.Host.Length == 0 || url.UserInfo.Length != 0 || baseUrl[url.Scheme.Length + 3] == '@'
            || !(url.Scheme == Uri.UriSchemeHttps || url.Scheme == Uri.UriSchemeHttp && IsLocal(url)))
            throw new ArgumentException("请显式提供 HTTPS 站点根地址，移除账号、查询参数和片段。", nameof(baseUrl));
        return new Uri(url.AbsoluteUri.TrimEnd('/') + "/");

        static bool IsLocal(Uri url) =>
            url.Host.Equals("localhost", StringComparison.OrdinalIgnoreCase)
            || IPAddress.TryParse(url.IdnHost, out var address) && IPAddress.IsLoopback(address);
    }

    internal static string Segment(Guid value) => value.ToString("D");

    internal static string Segment(string value)
    {
        if (string.IsNullOrEmpty(value) || value is "." or ".." || value.Any(char.IsControl))
            throw new ArgumentException("路径参数无效。", nameof(value));
        return Uri.EscapeDataString(value);
    }

    internal static string Query(params (string Key, object? Value)[] parameters)
    {
        var pairs = new List<string>();
        foreach (var (key, value) in parameters)
        {
            if (value is null) continue;
            var formatted = value switch
            {
                DateOnly date => date.ToString("yyyy-MM-dd", CultureInfo.InvariantCulture),
                TimeOnly time => time.ToString("HH:mm:ss.FFFFFFF", CultureInfo.InvariantCulture),
                bool flag => flag ? "true" : "false",
                _ => Convert.ToString(value, CultureInfo.InvariantCulture)!
            };
            pairs.Add(key + "=" + Uri.EscapeDataString(formatted));
        }
        return pairs.Count == 0 ? "" : "?" + string.Join('&', pairs);
    }

    private static JsonTypeInfo<T> Metadata<T>() =>
        (JsonTypeInfo<T>)(HolaJson.Default.GetTypeInfo(typeof(T))
            ?? PlatformJson.Default.GetTypeInfo(typeof(T))
            ?? throw new InvalidOperationException("缺少 JSON 类型定义。"));

    internal static HttpContent JsonBody<T>(T request)
    {
        ArgumentNullException.ThrowIfNull(request);
        var content = new ByteArrayContent(JsonSerializer.SerializeToUtf8Bytes(request, Metadata<T>()));
        content.Headers.ContentType = new MediaTypeHeaderValue("application/json");
        return content;
    }

    internal static HttpContent BinaryBody(ReadOnlyMemory<byte> body, string contentType, params string[] allowed)
    {
        if (allowed.Length != 0 && !allowed.Contains(contentType, StringComparer.Ordinal))
            throw new ArgumentException("不支持的媒体类型。", nameof(contentType));
        var content = new ReadOnlyMemoryContent(body);
        content.Headers.ContentType = new MediaTypeHeaderValue(contentType);
        return content;
    }

    // Only fixed SDK routes can receive a token. Delegated credentials additionally
    // require an explicit match against the session's approved resources.
    private async Task<HttpResponseMessage> SendAsync(HttpMethod verb, string path,
        CancellationToken cancellationToken, HttpContent? body,
        HttpCompletionOption completion = HttpCompletionOption.ResponseContentRead,
        string? clientVersion = null, string? gameVersion = null)
    {
        // Only buffered reads are eligible. Transfers never append a replay to a caller's stream.
        int retries = verb == HttpMethod.Get && body is null && completion == HttpCompletionOption.ResponseContentRead
            ? MaxReadRetries : 0;
        for (var attempt = 0; ; attempt++)
        {
            TimeSpan? retryAfter = null;
            using var request = new HttpRequestMessage(verb, path) { Content = body };
            var bearer = token ?? await session!.AccessAsync(verb, path, cancellationToken).ConfigureAwait(false);
            try
            {
                if (clientVersion != null) request.Headers.Add("X-Hola-Client-Version", clientVersion);
                if (gameVersion != null) request.Headers.Add("X-Hola-Game-Version", gameVersion);
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", bearer);
                var response = await http.SendAsync(request, completion, cancellationToken).ConfigureAwait(false);
                if (response.IsSuccessStatusCode) return response;
                using (response)
                {
                    var error = await HolaApiException.FromResponseAsync(response, bearer, cancellationToken, session != null)
                        .ConfigureAwait(false);
                    retryAfter = error.RetryAfter;
                    if (attempt >= retries || (int)error.StatusCode is not (429 or 502 or 503 or 504) ||
                        retryAfter > TimeSpan.FromSeconds(MaxRetryDelaySeconds) ||
                        (retryAfter is null && response.Headers.Contains("Retry-After")))
                        throw error;
                }
            }
            catch (HttpRequestException ex) when (attempt < retries && ex.HttpRequestError is
                HttpRequestError.ConnectionError or HttpRequestError.ResponseEnded or HttpRequestError.NameResolutionError)
            {
                // No response bytes have been exposed to the caller yet.
            }
            await Task.Delay(retryAfter ?? TimeSpan.FromMilliseconds(250 << attempt), cancellationToken)
                .ConfigureAwait(false);
        }
    }

    internal async Task<T> ReadAsync<T>(HttpMethod verb, string path, CancellationToken cancellationToken,
        HttpContent? body = null) where T : class
    {
        using var response = await SendAsync(verb, path, cancellationToken, body).ConfigureAwait(false);
        return await DecodeAsync<T>(response, cancellationToken).ConfigureAwait(false);
    }

    internal async Task<T?> OptionalAsync<T>(HttpMethod verb, string path, CancellationToken cancellationToken,
        HttpContent? body = null) where T : class
    {
        using var response = await SendAsync(verb, path, cancellationToken, body).ConfigureAwait(false);
        if (response.StatusCode == HttpStatusCode.NoContent) return null;
        return await DecodeAsync<T>(response, cancellationToken).ConfigureAwait(false);
    }

    private async Task<T> DecodeAsync<T>(HttpResponseMessage response, CancellationToken cancellationToken)
        where T : class
    {
        Validate(response, "application/json");
        try
        {
            if (session != null)
            {
                // Reject duplicate fields in delegated data before binding to a typed model.
                using var doc = await PlatformSession.ReadAsync(response, cancellationToken,
                    array: typeof(T).IsArray, maxBytes: typeof(T) == typeof(CloudSave) ? PlatformData.ResponseLimit :
                        typeof(T) == typeof(SharedPage) ? 300 * 1024 : 64 * 1024)
                    .ConfigureAwait(false);
                return doc.RootElement.Deserialize(Metadata<T>()) ?? throw InvalidResponse(response);
            }
            var stream = await response.Content.ReadAsStreamAsync(cancellationToken).ConfigureAwait(false);
            return await JsonSerializer.DeserializeAsync(stream, Metadata<T>(), cancellationToken).ConfigureAwait(false)
                ?? throw InvalidResponse(response);
        }
        catch (JsonException)
        {
            throw InvalidResponse(response);
        }
    }

    internal async Task NoContentAsync(HttpMethod verb, string path, CancellationToken cancellationToken,
        HttpContent? body = null)
    {
        using var response = await SendAsync(verb, path, cancellationToken, body).ConfigureAwait(false);
        if (response.StatusCode != HttpStatusCode.NoContent)
            throw InvalidResponse(response);
    }

    internal async Task<byte[]> DownloadAsync(HttpMethod verb, string path, CancellationToken cancellationToken,
        string contentType)
    {
        using var response = await SendAsync(verb, path, cancellationToken, null).ConfigureAwait(false);
        Validate(response, contentType);
        return await response.Content.ReadAsByteArrayAsync(cancellationToken).ConfigureAwait(false);
    }

    private void Validate(HttpResponseMessage response, string contentType)
    {
        if (response.StatusCode != HttpStatusCode.OK ||
            !string.Equals(response.Content.Headers.ContentType?.MediaType, contentType, StringComparison.OrdinalIgnoreCase))
            throw InvalidResponse(response);
    }

    // Redact the credential that was actually sent, even after concurrent renewal.
    private static HolaApiException InvalidResponse(HttpResponseMessage response) =>
        HolaApiException.InvalidResponse(response, response.RequestMessage!.Headers.Authorization!.Parameter!);

    private PlatformSession Session => session ?? throw new InvalidOperationException("请通过 HolaPlatform 获取应用授权。");

    internal async Task<HolaIdentity> MeAsync(CancellationToken ct)
    {
        var current = Session;
        using var response = await SendAsync(HttpMethod.Get, PlatformSession.ProfilePath, ct, null).ConfigureAwait(false);
        Validate(response, "application/json");
        return await current.IdentityAsync(response, ct).ConfigureAwait(false);
    }

    internal async Task<string> ServerTicketAsync(string challenge, CancellationToken ct)
    {
        if (challenge is not { Length: 64 } || !challenge.All(char.IsAsciiHexDigitLower))
            throw new ArgumentException("请使用应用服务器生成的 64 位小写十六进制随机值。", nameof(challenge));
        using var content = JsonBody(new TicketRequest(challenge));
        using var response = await SendAsync(HttpMethod.Post, PlatformSession.TicketPath, ct, content).ConfigureAwait(false);
        Validate(response, "application/json");
        using var doc = await PlatformSession.ReadAsync(response, ct).ConfigureAwait(false);
        var root = doc.RootElement;
        if (!root.TryGetProperty("ticket", out var value) || value.ValueKind != JsonValueKind.String ||
            value.GetString() is not { Length: > 4 and <= 2048 } ticket || !ticket.StartsWith("hpi_", StringComparison.Ordinal) ||
            !ticket.All(c => char.IsAsciiLetterOrDigit(c) || c is '-' or '_') ||
            !root.TryGetProperty("expiresIn", out var expires) || expires.ValueKind != JsonValueKind.Number ||
            !expires.TryGetInt32(out var ttl) || ttl != 60)
            throw new HolaPlatformException("invalid_response");
        return ticket;
    }

    internal async Task<T> TrainAsync<T>(HttpMethod method, string path, object? body, CancellationToken ct,
        string? clientVersion, string? gameVersion) where T : class
    {
        if (Session.ClientId != "hola-train" || !PlatformSession.TrainRoute(method, path) ||
            (method == HttpMethod.Post) != (body != null))
            throw new HolaPlatformException("insufficient_scope");
        using var content = body == null ? null : System.Net.Http.Json.JsonContent.Create(body);
        using var response = await SendAsync(method, path, ct, content,
            clientVersion: clientVersion, gameVersion: gameVersion).ConfigureAwait(false);
        Validate(response, "application/json");
        using var doc = await PlatformSession.ReadAsync(response, ct, array: typeof(T).IsArray,
            maxBytes: PlatformData.ResponseLimit).ConfigureAwait(false);
        return doc.RootElement.Deserialize<T>(TrainJson) ?? throw InvalidResponse(response);
    }

    private static readonly JsonSerializerOptions TrainJson = new(JsonSerializerDefaults.Web);
}
