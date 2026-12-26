using System.Net;
using System.Text.Json;

namespace Hola.Sdk;

/// <summary>HTTP 失败或成功响应与接口契约不符。HTTP 200 的业务回执由调用方核对。</summary>
public sealed class HolaApiException : Exception
{
    /// <summary>服务端实际返回的 HTTP 状态。</summary>
    public HttpStatusCode StatusCode { get; }

    /// <summary>业务错误码。响应缺失错误码时为 http_error，成功响应无法解析时为 invalid_response。</summary>
    public string Code { get; }

    /// <summary>错误类别。用于选择处理提示，不能据此判断写入是否成功。</summary>
    public string Category => (int)StatusCode switch
    {
        401 => "authentication",
        403 => "permission",
        429 => "rate_limit",
        >= 500 and < 600 => "server",
        >= 200 and < 300 => "invalid_response",
        _ => "request"
    };

    /// <summary>本次请求的追踪编号。</summary>
    public string? RequestId { get; }

    /// <summary>校验失败的字段。</summary>
    public string? ErrorField { get; }

    /// <summary>Retry-After 建议等待的时长。SDK 不会自动重放写请求。</summary>
    public TimeSpan? RetryAfter { get; }

    /// <summary>维护响应中本次请求是否已提交，缺少该字段时为 null。此前同号请求仍须单独核对。</summary>
    public bool? Submitted { get; }

    private HolaApiException(HttpStatusCode statusCode, string code, string message, string? requestId,
        string? errorField = null, TimeSpan? retryAfter = null, bool? submitted = null) : base(message)
    {
        StatusCode = statusCode;
        Code = code;
        RequestId = requestId;
        ErrorField = errorField;
        RetryAfter = retryAfter;
        Submitted = submitted;
    }

    private static string? HeaderId(HttpResponseMessage response, string token) =>
        response.Headers.TryGetValues("X-Request-Id", out var ids)
            ? ids.FirstOrDefault()?.Replace(token, "[redacted]", StringComparison.Ordinal) : null;

    internal static HolaApiException InvalidResponse(HttpResponseMessage response, string token) =>
        new(response.StatusCode, "invalid_response", "响应与接口契约不符，请先核对原操作结果。", HeaderId(response, token));

    internal static async Task<HolaApiException> FromResponseAsync(HttpResponseMessage response, string token,
        CancellationToken cancellationToken, bool delegated)
    {
        var retry = response.Headers.RetryAfter;
        var wait = retry?.Delta ?? retry?.Date - DateTimeOffset.UtcNow;
        if (wait < TimeSpan.Zero) wait = TimeSpan.Zero;
        var id = HeaderId(response, token);
        // Streaming downloads may return a non-seekable error stream without a known length.
        const int errorLimit = 64 * 1024;
        HttpStatusCode status = response.StatusCode;
        if (response.Content.Headers.ContentLength is not (0 or > errorLimit))
        {
            using var stream = await response.Content.ReadAsStreamAsync(cancellationToken).ConfigureAwait(false);
            byte[] bytes = new byte[response.Content.Headers.ContentLength ?? (errorLimit + 1)];
            int length = await stream.ReadAtLeastAsync(bytes, bytes.Length, false, cancellationToken).ConfigureAwait(false);
            try
            {
                if (length is 0 or > errorLimit) return Fallback();
                using var json = JsonDocument.Parse(bytes.AsMemory(0, length));
                if (json.RootElement.ValueKind == JsonValueKind.Object)
                {
                    // A delegated error code can determine whether a cloud slot is considered empty.
                    if (delegated && !PlatformSession.UniqueFields(json.RootElement)) return Fallback();
                    string? Field(string name) => json.RootElement.TryGetProperty(name, out var item)
                        && item.ValueKind == JsonValueKind.String
                        ? item.GetString()?.Replace(token, "[redacted]", StringComparison.Ordinal) : null;
                    bool? submitted = json.RootElement.TryGetProperty("submitted", out var value)
                        && value.ValueKind is JsonValueKind.True or JsonValueKind.False ? value.GetBoolean() : null;
                    return new(response.StatusCode, Field("code") ?? "http_error", Field("message") ?? "接口请求失败。",
                        Field("requestId") ?? id, Field("errorField"), wait, submitted);
                }
            }
            catch (JsonException) { /* Proxies may return an HTML error page. Keep the status and safe headers. */ }
            catch (InvalidOperationException) when (delegated) { /* Invalid Unicode in delegated error text. */ }
        }
        return Fallback();

        HolaApiException Fallback() => new(status, "http_error", $"HTTP {(int)status}", id, retryAfter: wait);
    }
}
