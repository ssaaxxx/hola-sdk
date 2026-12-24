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
    /// <summary>当前账号在本应用的云存档。需 cloud.save。</summary>
    public PlatformCloud Cloud { get; }
    /// <summary>上报或读取成就进度。需 achievements。</summary>
    public PlatformAchievements Achievements { get; }
    /// <summary>提交分数和查询榜单。需 leaderboards。</summary>
    public PlatformLeaderboards Leaderboards { get; }

    private HolaPlatform(HolaApp app, PlatformPipe pipe)
    {
        App = app;
        User = new(app);
        Activity = new(pipe);
        Stats = new(pipe);
        Share = new(pipe);
        Store = new(pipe);
        Cloud = new(app.Api);
        Achievements = new(app.Api);
        Leaderboards = new(app.Api);
    }

    /// <summary>通过本机已登录的 Hola Chat 请求授权，成功后开始计时。不会打开浏览器。</summary>
    /// <param name="baseUrl">与聊天客户端一致的站点地址，仅含协议、主机和可选端口。</param>
    /// <param name="clientId">已通过审核的第三方应用编号。</param>
    /// <param name="scopes">默认仅 profile，按需增加 wallet.read、cloud.save、achievements 或 leaderboards。</param>
    /// <param name="timeout">单次 HTTP 请求超时。桌面授权最多等待三分钟。</param>
    /// <param name="maxReadRetries">只读资源的额外尝试次数，0～3。授权及动态操作不会重放。</param>
    /// <param name="cancellationToken">取消等待。已确认的授权需另行撤销。</param>
    public static Task<HolaPlatform> ConnectAsync(string baseUrl, string clientId,
        IEnumerable<string>? scopes = null, TimeSpan? timeout = null, int maxReadRetries = 0,
        CancellationToken cancellationToken = default) =>
        ConnectPipeAsync(baseUrl, clientId, scopes, timeout, maxReadRetries, cancellationToken, null);

    internal static async Task<HolaPlatform> ConnectPipeAsync(string baseUrl, string clientId,
        IEnumerable<string>? scopes, TimeSpan? timeout, int maxReadRetries, CancellationToken ct, string? testPipe)
    {
        var site = HolaClient.SiteRoot(baseUrl);
        if (site.AbsolutePath != "/" || baseUrl.TrimEnd('/').AsSpan(baseUrl.IndexOf("://", StringComparison.Ordinal) + 3).Contains('/'))
            throw new ArgumentException("桌面授权需要站点根地址。", nameof(baseUrl));
        if (clientId is not { Length: 36 } || !clientId.StartsWith("app-", StringComparison.Ordinal) ||
            !PlatformLoginProof.ValidId(clientId[4..]))
            throw new ArgumentException("请使用已通过审核的第三方应用编号。", nameof(clientId));
        var scope = HolaOAuth.Scope(scopes);
        HolaClient.ValidateReadRetries(maxReadRetries);
        ct.ThrowIfCancellationRequested();
        if (!OperatingSystem.IsWindows()) throw new HolaOAuthException("unsupported_platform");
        using var process = Process.GetCurrentProcess();
        var name = testPipe ?? "Hola.Apps.1." + process.SessionId.ToString(CultureInfo.InvariantCulture);
        var http = HolaClient.CreateHttp(site, timeout);
        PlatformPipe? pipe = null;
        try
        {
            http.MaxResponseContentBufferSize = PlatformData.ResponseLimit;
            pipe = new PlatformPipe(name);
            var origin = new UriBuilder(site) { Host = site.IdnHost }.Uri.GetLeftPart(UriPartial.Authority);
            var proof = PlatformLoginProof.Create();
            var reply = await pipe.AuthorizeAsync(origin, clientId, scope, proof, ct).ConfigureAwait(false);
            var grant = await proof.RedeemAsync(reply, (code, verifier) =>
                OAuthSession.CreateAsync(http, clientId, scope, (code, "com.hola.apps:/oauth/callback", verifier), ct),
                static result => result.Revision, static () => new HolaOAuthException("invalid_response"), ct)
                .ConfigureAwait(false);
            await pipe.SendAsync(true, "", ct, activating: true).ConfigureAwait(false);
            grant.Desktop = pipe;
            return new(new HolaApp(new HolaClient(http, grant) { MaxReadRetries = maxReadRetries }), pipe);
        }
        catch
        {
            pipe?.Dispose();
            http.Dispose();
            throw;
        }
    }

    /// <summary>结束计时并撤销本次应用授权。</summary>
    public Task RevokeAsync(CancellationToken cancellationToken = default) => App.RevokeAsync(cancellationToken);

    /// <summary>停止动态、计时并释放本机连接。不会撤销授权。</summary>
    public void Dispose() => App.Dispose();
}

/// <summary>应用授权范围内的本人资料。</summary>
public sealed class PlatformUser
{
    private readonly HolaApp app;
    internal PlatformUser(HolaApp app) => this.app = app;

    /// <summary>查询当前用户的标识和名称。</summary>
    public Task<HolaIdentity> GetAsync(CancellationToken cancellationToken = default) => app.MeAsync(cancellationToken);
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

    internal Task<PlatformReceipt> AuthorizeAsync(string site, string clientId, string scope,
        PlatformLoginProof proof, CancellationToken ct) => RequestAsync("connect", writer =>
    {
        writer.WriteString("site", site);
        writer.WriteString("clientId", clientId);
        writer.WriteString("scope", scope);
        writer.WriteString("state", proof.State);
        writer.WriteString("codeChallenge", proof.Challenge);
    }, root =>
    {
        var code = root.GetProperty("code").GetString();
        if (root.EnumerateObject().Count() != 4 || !OAuthSession.IsSecret(code, "hac_"))
            throw new HolaOAuthException("invalid_response");
        return new PlatformReceipt(root.GetProperty("state").GetString(), code, root.GetProperty("revision").GetString());
    }, ConsentSeconds, ct);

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
                throw new HolaOAuthException("invalid_response");
            return new HolaPlayStats(elapsed, total);
        }, activating ? ActivationSeconds : CommandSeconds, ct);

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
            ? root.GetProperty("shared").GetBoolean() : throw new HolaOAuthException("invalid_response"),
            ConsentSeconds, ct);
    }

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
                writer.WriteNumber("v", 1);
                writer.WriteString("type", type);
                payload(writer);
                writer.WriteEndObject();
            }
            var length = checked((int)buffer.Length - 4);
            if (length is < 1 or > Limit) throw new HolaOAuthException("invalid_request");
            var bytes = buffer.GetBuffer();
            BinaryPrimitives.WriteInt32LittleEndian(bytes, length);
            sharing = type == "share" && pipe.IsConnected;
            storeWrite = type is "store_purchase" or "store_consume" && pipe.IsConnected;
            await pipe.WriteAsync(bytes.AsMemory(0, length + 4), token).ConfigureAwait(false);
            await pipe.ReadExactlyAsync(bytes.AsMemory(0, 4), token).ConfigureAwait(false);
            length = BinaryPrimitives.ReadInt32LittleEndian(bytes);
            if (length is < 1 or > Limit) throw new HolaOAuthException("invalid_response");
            var reply = new byte[length];
            await pipe.ReadExactlyAsync(reply, token).ConfigureAwait(false);
            using var json = JsonDocument.Parse(reply);
            var root = json.RootElement;
            if (!root.GetProperty("v").TryGetInt32(out var version) || version != 1)
                throw new HolaOAuthException("invalid_response");
            if (!root.TryGetProperty("error", out var error)) return parse(root);
            var value = error.GetString();
            if (type.StartsWith("store_", StringComparison.Ordinal) && root.EnumerateObject().Count() == 2 &&
                value is "store_unavailable" or "store_conflict" or HolaOAuthException.StoreUnknown)
                throw new HolaOAuthException(value);
            if (sharing && value == HolaOAuthException.ShareUnknown && root.EnumerateObject().Count() == 2)
                throw new HolaOAuthException(value);
            if (root.EnumerateObject().Count() == 2 && value is "invalid_request" or "invalid_client" or "site_mismatch"
                or "access_denied" or "login_required" or "temporarily_unavailable" or "already_connected"
                or "insufficient_scope" or "invalid_grant" or "unsupported_version")
                throw new HolaOAuthException(value);
            throw new HolaOAuthException("invalid_response");
        }
        catch (HolaOAuthException error) when (error.Code is "store_conflict" or "store_unavailable")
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
                or JsonException or HolaOAuthException { Code: "invalid_response" })
                throw new HolaOAuthException(HolaOAuthException.StoreUnknown);
            if (sharing && error is OperationCanceledException or IOException or UnauthorizedAccessException
                or TimeoutException or KeyNotFoundException or InvalidOperationException or JsonException
                or HolaOAuthException { Code: "invalid_response" })
                throw new HolaOAuthException(HolaOAuthException.ShareUnknown);
            if (error is OperationCanceledException) throw new HolaOAuthException("timeout");
            if (error is IOException or UnauthorizedAccessException or ObjectDisposedException or TimeoutException)
                throw new HolaOAuthException(opening ? "desktop_unavailable" : "desktop_disconnected");
            if (error is KeyNotFoundException or InvalidOperationException or JsonException)
                throw new HolaOAuthException("invalid_response");
            throw;
        }
        finally { gate.Release(); }
    }
}
