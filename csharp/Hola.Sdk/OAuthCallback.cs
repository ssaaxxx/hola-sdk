using System.Diagnostics;
using System.Net;
using System.Net.Sockets;
using System.Text;

namespace Hola.Sdk;

// One short-lived IPv4 loopback endpoint per browser authorization.
// Never put a credential in a response or include the callback URL in errors.
internal static class OAuthCallback
{
    private const string Path = "/oauth/callback";

    internal static async Task<(string Code, string Redirect, string Verifier)> ReceiveAsync(
        Uri site, string clientId, string scope, Func<Uri, CancellationToken, Task>? openBrowser, CancellationToken ct)
    {
        ct.ThrowIfCancellationRequested();
        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(ct);
        deadline.CancelAfter(TimeSpan.FromMinutes(3));
        using var listener = new TcpListener(IPAddress.Loopback, 0) { ExclusiveAddressUse = true };
        listener.Start(4);
        var host = listener.LocalEndpoint.ToString()!;
        var redirect = $"http://{host}{Path}";
        var proof = PlatformLoginProof.Create();
        var state = proof.State;
        var verifier = proof.Verifier;
        var challenge = proof.Challenge;
        var url = new Uri(site, "oauth/authorize" + HolaClient.Query(
            ("client_id", clientId), ("response_type", "code"), ("scope", scope),
            ("redirect_uri", redirect), ("state", state), ("code_challenge", challenge),
            ("code_challenge_method", "S256")));
        var issuer = new UriBuilder(site) { Host = site.IdnHost }.Uri.GetLeftPart(UriPartial.Authority);

        // Start accepting before launching. An injected browser may await the callback itself.
        var pending = ListenAsync(listener, host, state, issuer, deadline.Token);
        try
        {
            if (openBrowser is null)
                Process.Start(new ProcessStartInfo(url.AbsoluteUri) { UseShellExecute = true })?.Dispose();
            else
                await openBrowser(url, deadline.Token).WaitAsync(deadline.Token).ConfigureAwait(false);
            var code = await pending.ConfigureAwait(false);
            if (code.Length == 0) throw new HolaOAuthException("access_denied");
            return (code, redirect, verifier);
        }
        finally
        {
            deadline.Cancel();
            await ((Task)pending).ConfigureAwait(ConfigureAwaitOptions.SuppressThrowing);
        }
    }

    private static async Task<string> ListenAsync(TcpListener listener, string host, string state,
        string issuer, CancellationToken ct)
    {
        while (true)
        {
            using var socket = await listener.AcceptTcpClientAsync(ct).ConfigureAwait(false);
            using var timeout = CancellationTokenSource.CreateLinkedTokenSource(ct);
            timeout.CancelAfter(TimeSpan.FromSeconds(2));
            string? code = null;
            try
            {
                var stream = socket.GetStream();
                code = await ReadAsync(stream, host, state, issuer, timeout.Token).ConfigureAwait(false);
                var status = code is null ? "400 Bad Request" : "200 OK";
                var result = code switch { null => "无效的授权回调", "" => "已取消授权", _ => "请返回应用确认授权结果" };
                var body = Encoding.UTF8.GetBytes($"Hola\n\n{result}。可以关闭此页面。");
                var head = Encoding.ASCII.GetBytes($"HTTP/1.1 {status}\r\nConnection: close\r\nCache-Control: no-store\r\n" +
                    "Referrer-Policy: no-referrer\r\nContent-Security-Policy: default-src 'none'; frame-ancestors 'none'\r\n" +
                    $"Content-Type: text/plain; charset=utf-8\r\nContent-Length: {body.Length}\r\n\r\n");
                await stream.WriteAsync(head, timeout.Token).ConfigureAwait(false);
                await stream.WriteAsync(body, timeout.Token).ConfigureAwait(false);
            }
            catch (Exception ex) when (ex is IOException or OperationCanceledException or SocketException)
            {
                // Closing the tab after a valid request need not lose the code.
            }
            if (code != null) return code;
        }
    }

    private static async Task<string?> ReadAsync(NetworkStream stream, string host, string state,
        string issuer, CancellationToken ct)
    {
        var buffer = new byte[12 * 1024];
        int count = 0;
        do
        {
            if (count == buffer.Length) return null;
            var n = await stream.ReadAsync(buffer.AsMemory(count), ct).ConfigureAwait(false);
            if (n == 0) return null;
            count += n;
        } while (buffer.AsSpan(0, count).IndexOf("\r\n\r\n"u8) < 0);

        var lines = Encoding.ASCII.GetString(buffer, 0, count).Split("\r\n");
        var request = lines[0].Split(' ');
        const string prefix = Path + "?";
        if (request is not ["GET", _, "HTTP/1.1"] || !request[1].StartsWith(prefix, StringComparison.Ordinal) ||
            request[1].Contains('#') || lines[^1] != "" || lines[^2] != "") return null;
        var hosts = lines.Where(line => line.StartsWith("Host:", StringComparison.OrdinalIgnoreCase)).ToArray();
        if (hosts.Length != 1 || hosts[0][5..].Trim() != host) return null;

        var values = new Dictionary<string, string>();
        foreach (var pair in request[1][prefix.Length..].Split('&'))
        {
            int i = pair.IndexOf('=');
            if (i <= 0 || !values.TryAdd(WebUtility.UrlDecode(pair[..i]), WebUtility.UrlDecode(pair[(i + 1)..])))
                return null;
        }
        if (values.Count != 3 || values.GetValueOrDefault("state") != state || values.GetValueOrDefault("iss") != issuer)
            return null;
        if (values.GetValueOrDefault("error") == "access_denied") return "";
        var code = values.GetValueOrDefault("code");
        return OAuthSession.IsSecret(code, "hac_") ? code : null;
    }
}
