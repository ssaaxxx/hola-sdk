using System.Buffers.Binary;
using System.Diagnostics;
using System.Globalization;
using System.IO.Pipes;
using System.Security.Principal;
using System.Text;
using System.Text.Json;

namespace Hola.Sdk;

/// <summary>当前会话和本机累计的有效运行时间。按应用、站点和账号隔离。</summary>
/// <param name="ElapsedSeconds">本次连接的有效秒数。</param>
/// <param name="TotalSeconds">含本次连接的本机累计有效秒数。</param>
public sealed record HolaPlayStats(long ElapsedSeconds, long TotalSeconds);

/// <summary>已在 Windows 桌面端确认的应用会话。退出时释放连接，授权仍由用户管理。</summary>
public sealed class HolaPlatform : IDisposable
{
    /// <summary>同一份应用授权的业务接口。只能访问已获授权的资源。</summary>
    public HolaApp App { get; }
    /// <summary>获取当前账号。</summary>
    public PlatformUser User { get; }
    /// <summary>更新动态或暂停计时。</summary>
    public PlatformActivity Activity { get; }
    /// <summary>读取游玩时长。</summary>
    public PlatformStats Stats { get; }
    /// <summary>让用户在 Hola Chat 内确认分享内容和接收会话。</summary>
    public PlatformShare Share { get; }
    /// <summary>通过 Hola Chat 逐笔确认购买，查看或恢复本应用的订单。</summary>
    public PlatformStore Store { get; }
    /// <summary>读取本应用的 DLC 权益和安装状态。</summary>
    public PlatformDlc Dlc { get; }
    /// <summary>当前账号在本应用的云存档。需 cloud.save。</summary>
    public PlatformCloud Cloud { get; }
    /// <summary>按应用隔离的共享空间。</summary>
    public PlatformShared Shared { get; }
    /// <summary>上报或读取成就进度。需 achievements。</summary>
    public PlatformAchievements Achievements { get; }
    /// <summary>提交分数和查询榜单。需 leaderboards。</summary>
    public PlatformLeaderboards Leaderboards { get; }
    /// <summary>只读同玩好友。需 friends。</summary>
    public PlatformFriends Friends { get; }

    /// <summary>本次连接的站点源地址，不含末尾斜杠。</summary>
    public string BaseUrl { get; }
    /// <summary>应用中心提供的应用编号。</summary>
    public string ClientId { get; }

    private HolaPlatform(HolaApp app, PlatformPipe pipe, PlatformSession session, string origin)
    {
        App = app;
        User = new(app, session);
        BaseUrl = origin;
        ClientId = session.ClientId;
        Activity = new(pipe);
        Stats = new(pipe);
        Share = new(pipe);
        Store = new(pipe);
        Dlc = new(pipe);
        Cloud = new(app.Api);
        Shared = new(app.Api);
        Achievements = new(app.Api);
        Leaderboards = new(app.Api);
        Friends = new(app.Api, pipe, session.User.Id);
    }

    /// <summary>连接启动此应用的 Windows 版 Hola Chat，成功后开始计时。</summary>
    /// <param name="timeout">单次 HTTP 请求超时，默认 100 秒。</param>
    /// <param name="maxReadRetries">只读资源的额外尝试次数，0～3。桌面操作与写入不会重放。</param>
    /// <param name="cancellationToken">取消等待。</param>
    public static Task<HolaPlatform> ConnectAsync(TimeSpan? timeout = null, int maxReadRetries = 0,
        CancellationToken cancellationToken = default) =>
        ConnectPipeAsync(Environment.GetEnvironmentVariable("HOLA_BASE_URL"),
            Environment.GetEnvironmentVariable("HOLA_CLIENT_ID"), timeout, maxReadRetries, cancellationToken, null);

    internal static async Task<HolaPlatform> ConnectPipeAsync(string? baseUrl, string? clientId,
        TimeSpan? timeout, int maxReadRetries, CancellationToken ct, string? testPipe)
    {
        if (string.IsNullOrEmpty(baseUrl) || string.IsNullOrEmpty(clientId))
            throw new HolaPlatformException("desktop_unavailable");
        var site = HolaClient.SiteRoot(baseUrl);
        var authority = baseUrl[(baseUrl.IndexOf("://", StringComparison.Ordinal) + 3)..];
        if (site.AbsolutePath != "/" || authority.TrimEnd('/').Contains('/') || authority.Contains('%') ||
            authority.TrimEnd('/').EndsWith(':') || site.Port == 0 || authority.EndsWith("//", StringComparison.Ordinal))
            throw new ArgumentException("应用中心需要站点源地址。", nameof(baseUrl));
        if (clientId != "hola-train" && (clientId.Length != 36 || !clientId.StartsWith("app-", StringComparison.Ordinal) ||
            !PlatformProfile.ValidId(clientId[4..])))
            throw new HolaPlatformException("invalid_client");
        HolaClient.ValidateReadRetries(maxReadRetries);
        ct.ThrowIfCancellationRequested();
        if (!OperatingSystem.IsWindows()) throw new HolaPlatformException("unsupported_platform");
        using var process = Process.GetCurrentProcess();
        var name = testPipe ?? "Hola.Apps.2." + process.SessionId.ToString(CultureInfo.InvariantCulture);
        var origin = new UriBuilder(site) { Host = site.IdnHost }.Uri.GetLeftPart(UriPartial.Authority);
        var http = HolaClient.CreateHttp(new Uri(origin), timeout);
        PlatformPipe? pipe = null;
        try
        {
            http.MaxResponseContentBufferSize = PlatformData.ResponseLimit;
            pipe = new PlatformPipe(name);
            var grant = await pipe.ConnectAsync(origin, clientId, ct).ConfigureAwait(false);
            await pipe.SendAsync(true, "", ct, activating: true).ConfigureAwait(false);
            var session = new PlatformSession(pipe, clientId, grant);
            var client = new HolaClient(http, session) { MaxReadRetries = maxReadRetries };
            return new(new HolaApp(client), pipe, session, origin);
        }
        catch
        {
            pipe?.Dispose();
            http.Dispose();
            throw;
        }
    }

    internal Task<T> TrainAsync<T>(HttpMethod method, string path, object? body, CancellationToken ct,
        string? clientVersion = null, string? gameVersion = null) where T : class =>
        App.Api.TrainAsync<T>(method, path, body, ct, clientVersion, gameVersion);

    /// <summary>停止动态、计时并释放本机连接和会话。</summary>
    public void Dispose() => App.Dispose();
}

/// <summary>应用授权范围内的本人资料。</summary>
public sealed class PlatformUser
{
    private readonly HolaApp app;
    private readonly PlatformSession session;
    internal PlatformUser(HolaApp app, PlatformSession session) => (this.app, this.session) = (app, session);

    /// <summary>本次连接的用户标识，无需额外请求。</summary>
    public string Id => session.User.Id;
    /// <summary>最近一次确认的用户名称，无需额外请求。</summary>
    public string Name => session.User.Name;

    /// <summary>查询当前用户的标识和名称。</summary>
    public Task<HolaIdentity> GetAsync(CancellationToken cancellationToken = default) => app.MeAsync(cancellationToken);

    /// <summary>凭应用服务器的一次性挑战获取短时登录票据，仅供该服务器核验登录。</summary>
    public Task<string> GetServerTicketAsync(string challenge, CancellationToken cancellationToken = default) =>
        app.Api.ServerTicketAsync(challenge, cancellationToken);
}

/// <summary>桌面动态。分享范围由聊天客户端和用户决定。</summary>
public sealed class PlatformActivity
{
    private readonly PlatformPipe pipe;
    internal PlatformActivity(PlatformPipe pipe) => this.pipe = pipe;

    /// <summary>开始或继续计时，设置动态。限 48 个 Unicode 标量的单行文字，空串恢复默认。</summary>
    public Task SetAsync(string detail, CancellationToken cancellationToken = default)
    {
        CheckLine(detail, 48);
        return pipe.SendAsync(true, detail, cancellationToken);
    }

    internal static void CheckLine(string detail, int limit)
    {
        ArgumentNullException.ThrowIfNull(detail);
        var count = 0;
        if (detail != detail.Trim()) throw new ArgumentException("文本不能以空白开头或结尾。", nameof(detail));
        for (var i = 0; i < detail.Length;)
        {
            if (!Rune.TryGetRuneAt(detail, i, out var rune) || ++count > limit ||
                Rune.GetUnicodeCategory(rune) is UnicodeCategory.Control or UnicodeCategory.Format or
                    UnicodeCategory.LineSeparator or UnicodeCategory.ParagraphSeparator)
                throw new ArgumentException($"请提供不超过 {limit} 个字符的单行文本。", nameof(detail));
            i += rune.Utf16SequenceLength;
        }
    }

    /// <summary>暂停计时并清除动态。</summary>
    public Task PauseAsync(CancellationToken cancellationToken = default) => pipe.SendAsync(false, "", cancellationToken);

    /// <summary>继续计时并使用默认动态。</summary>
    public Task ResumeAsync(CancellationToken cancellationToken = default) => pipe.SendAsync(true, "", cancellationToken);
}

/// <summary>每次分享均需用户在 Hola Chat 内确认。取消返回 false。share_outcome_unknown 表示可能已送达，不能自动重发。</summary>
public sealed class PlatformShare
{
    private readonly PlatformPipe pipe;
    internal PlatformShare(PlatformPipe pipe) => this.pipe = pipe;

    /// <summary>分享应用，可附加最多 120 个字符的单行文字。</summary>
    public Task<bool> AppAsync(string text = "", CancellationToken cancellationToken = default) =>
        pipe.ShareAsync("app", text, cancellationToken);

    /// <summary>分享邀请，文字必填。</summary>
    public Task<bool> InviteAsync(string text, CancellationToken cancellationToken = default) =>
        pipe.ShareAsync("invite", text, cancellationToken);

    /// <summary>分享战绩，文字必填。</summary>
    public Task<bool> ResultAsync(string text, CancellationToken cancellationToken = default) =>
        pipe.ShareAsync("result", text, cancellationToken);
}

/// <summary>桌面端的本机游玩统计。</summary>
public sealed class PlatformStats
{
    private readonly PlatformPipe pipe;
    internal PlatformStats(PlatformPipe pipe) => this.pipe = pipe;

    /// <summary>获取当前连接及本机累计时长。</summary>
    public Task<HolaPlayStats> GetAsync(CancellationToken cancellationToken = default) => pipe.SendAsync(null, "", cancellationToken);
}

// Frame replies have no sequence numbers. Serialize exchanges, and abandon
// the stream on uncertain outcomes so a delayed reply cannot answer a later call.
internal sealed class PlatformPipe(string name) : IDisposable
{
    private readonly NamedPipeClientStream pipe = new(".", name, PipeDirection.InOut,
        PipeOptions.Asynchronous | PipeOptions.CurrentUserOnly, TokenImpersonationLevel.Identification);
    private readonly SemaphoreSlim gate = new(1, 1);
    private const int Limit = 8192;
    private const int ConsentSeconds = 180;
    // Only the first activity requires the host to verify the grant with the site.
    private const int ActivationSeconds = 60;
    private const int CommandSeconds = 5;

    public void Dispose() => pipe.Dispose();

    internal bool Connected => pipe.IsConnected;

    internal Task<PlatformGrant> ConnectAsync(string site, string clientId, CancellationToken ct) =>
        RequestAsync("connect", writer =>
        {
            writer.WriteString("site", site);
            writer.WriteString("clientId", clientId);
        }, root => new PlatformGrant(root, clientId, null), ConsentSeconds, ct);

    internal Task<PlatformGrant> RenewAsync(string clientId, PlatformGrant previous, CancellationToken ct) =>
        RequestAsync("renew", _ => { }, root => new PlatformGrant(root, clientId, previous), ActivationSeconds, ct);

    internal Task<HolaPlayStats> SendAsync(bool? active, string detail, CancellationToken ct, bool activating = false) =>
        RequestAsync(active.HasValue ? "activity" : "stats", writer =>
        {
            if (active is not { } playing) return;
            writer.WriteBoolean("active", playing);
            writer.WriteString("detail", detail);
        }, root =>
        {
            if (root.EnumerateObject().Count() != 3 ||
                !root.GetProperty("elapsedSeconds").TryGetInt64(out var elapsed) ||
                !root.GetProperty("totalSeconds").TryGetInt64(out var total) || elapsed < 0 || total < elapsed)
                throw new HolaPlatformException("invalid_response");
            return new HolaPlayStats(elapsed, total);
        }, activating ? ActivationSeconds : CommandSeconds, ct);

    internal Task<bool> OpenProfileAsync(string userId, CancellationToken ct) =>
        RequestAsync("friend_profile", writer => writer.WriteString("userId", userId),
            root => root.EnumerateObject().Count() == 2 ? root.GetProperty("opened").GetBoolean()
                : throw new HolaPlatformException("invalid_response"), ActivationSeconds, ct);

    internal Task<bool> ShareAsync(string kind, string text, CancellationToken ct)
    {
        PlatformActivity.CheckLine(text, 120);
        if (kind != "app") ArgumentException.ThrowIfNullOrEmpty(text);
        if (text.Contains("://", StringComparison.Ordinal) || text.Contains("www.", StringComparison.OrdinalIgnoreCase))
            throw new ArgumentException("分享内容不能包含链接。", nameof(text));
        return RequestAsync("share", writer =>
        {
            writer.WriteString("kind", kind);
            writer.WriteString("text", text);
        }, root => root.EnumerateObject().Count() == 2
            ? root.GetProperty("shared").GetBoolean() : throw new HolaPlatformException("invalid_response"),
            ConsentSeconds, ct);
    }

    internal Task<T> DlcAsync<T>(string type, Action<Utf8JsonWriter> payload, Func<JsonElement, T> parse,
        CancellationToken ct) => RequestAsync(type, payload, parse, ActivationSeconds, ct);

    internal Task<T> StoreAsync<T>(string type, Action<Utf8JsonWriter> payload, Func<JsonElement, T> parse,
        CancellationToken ct) => RequestAsync(type, payload, parse,
            type == "store_purchase" ? ConsentSeconds : ActivationSeconds, ct);

    private async Task<T> RequestAsync<T>(string type, Action<Utf8JsonWriter> payload,
        Func<JsonElement, T> parse, int timeoutSeconds, CancellationToken ct)
    {
        await gate.WaitAsync(ct).ConfigureAwait(false);
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        var token = deadline.Token;
        var opening = type == "connect";
        var sharing = false;
        var storeWrite = false;
        try
        {
            if (opening) await pipe.ConnectAsync(2000, token).ConfigureAwait(false);
            deadline.CancelAfter(TimeSpan.FromSeconds(timeoutSeconds));
            using var buffer = new MemoryStream();
            buffer.Position = 4;
            using (var writer = new Utf8JsonWriter(buffer))
            {
                writer.WriteStartObject();
                writer.WriteNumber("v", 2);
                writer.WriteString("type", type);
                payload(writer);
                writer.WriteEndObject();
            }
            var length = checked((int)buffer.Length - 4);
            if (length is < 1 or > Limit) throw new HolaPlatformException("invalid_request");
            var bytes = buffer.GetBuffer();
            BinaryPrimitives.WriteInt32LittleEndian(bytes, length);
            sharing = type == "share" && pipe.IsConnected;
            storeWrite = type is "store_purchase" or "store_consume" && pipe.IsConnected;
            await pipe.WriteAsync(bytes.AsMemory(0, length + 4), token).ConfigureAwait(false);
            await pipe.ReadExactlyAsync(bytes.AsMemory(0, 4), token).ConfigureAwait(false);
            length = BinaryPrimitives.ReadInt32LittleEndian(bytes);
            if (length is < 1 or > Limit) throw new HolaPlatformException("invalid_response");
            var reply = new byte[length];
            await pipe.ReadExactlyAsync(reply, token).ConfigureAwait(false);
            using var json = JsonDocument.Parse(reply);
            var root = json.RootElement;
            if (!root.GetProperty("v").TryGetInt32(out var version) || version != 2 ||
                !PlatformSession.UniqueFields(root))
                throw new HolaPlatformException("invalid_response");
            if (!root.TryGetProperty("error", out var error)) return parse(root);
            var value = error.GetString();
            if (type is "dlc_get" or "dlc_list" && value == "dlc_unavailable" && root.EnumerateObject().Count() == 2)
                throw new HolaPlatformException(value);
            if (type.StartsWith("store_", StringComparison.Ordinal) && root.EnumerateObject().Count() == 2 &&
                value is "store_unavailable" or "store_conflict" or HolaPlatformException.StoreUnknown)
                throw new HolaPlatformException(value);
            if (sharing && value == HolaPlatformException.ShareUnknown && root.EnumerateObject().Count() == 2)
                throw new HolaPlatformException(value);
            if (root.EnumerateObject().Count() == 2 && value is "invalid_request" or "invalid_client" or "site_mismatch"
                or "access_denied" or "login_required" or "temporarily_unavailable" or "already_connected"
                or "insufficient_scope" or "invalid_grant" or "unsupported_version")
                throw new HolaPlatformException(value);
            throw new HolaPlatformException("invalid_response");
        }
        catch (HolaPlatformException error) when (error.Code is "store_conflict" or "store_unavailable" or "dlc_unavailable")
        {
            // A complete business rejection leaves the frame boundary intact.
            throw;
        }
        catch (Exception error)
        {
            Dispose();
            if (ct.IsCancellationRequested) ct.ThrowIfCancellationRequested();
            if (storeWrite && error is OperationCanceledException or IOException or UnauthorizedAccessException
                or TimeoutException or ObjectDisposedException or KeyNotFoundException or InvalidOperationException
                or JsonException or HolaPlatformException { Code: "invalid_response" })
                throw new HolaPlatformException(HolaPlatformException.StoreUnknown);
            if (sharing && error is OperationCanceledException or IOException or UnauthorizedAccessException
                or TimeoutException or KeyNotFoundException or InvalidOperationException or JsonException
                or HolaPlatformException { Code: "invalid_response" })
                throw new HolaPlatformException(HolaPlatformException.ShareUnknown);
            if (error is OperationCanceledException) throw new HolaPlatformException("timeout");
            if (error is IOException or UnauthorizedAccessException or ObjectDisposedException or TimeoutException)
                throw new HolaPlatformException(opening ? "desktop_unavailable" : "desktop_disconnected");
            if (error is KeyNotFoundException or InvalidOperationException or JsonException)
                throw new HolaPlatformException("invalid_response");
            throw;
        }
        finally { gate.Release(); }
    }
}
