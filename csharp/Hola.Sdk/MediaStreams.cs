using System.Net;
using System.Net.Http.Headers;

namespace Hola.Sdk;

public sealed partial class MediaClient
{
    /// <summary>流式上传不超过 2 MiB 的 JPEG、PNG、GIF 或 WebP。进度为累计上传字节数。</summary>
    public Task<ChatMediaItem> UploadImageFromAsync(string operationId, Stream source, string contentType,
        IProgress<long>? progress = null, CancellationToken cancellationToken = default)
    {
        if (!UploadImageTypes.Contains(contentType, StringComparer.Ordinal))
            throw new ArgumentException("不支持的媒体类型。", nameof(contentType));
        return client.ReadAsync<ChatMediaItem>(HttpMethod.Put, UploadImagePath(operationId), cancellationToken,
            new UploadContent(source, contentType, progress, 2 * 1024 * 1024));
    }

    /// <summary>从站内接口下载 WebP 大图或缩略图，返回写入字节数。普通聊天图片需提供来源消息 ID。</summary>
    public Task<long> DownloadImageToAsync(string mediaId, string variant, Stream destination,
        string? messageId = null, IProgress<long>? progress = null, CancellationToken cancellationToken = default) =>
        client.DownloadToAsync(DownloadImagePath(mediaId, variant, messageId), DownloadImageType,
            destination, progress, cancellationToken);

    /// <summary>从当前位置上传至流末尾。进度为已写入请求的累计字节数，业务成功以回执为准。流由调用方管理。</summary>
    public Task<ChatFileItem> UploadFileFromAsync(string operationId, string name, Stream source,
        IProgress<long>? progress = null, CancellationToken cancellationToken = default) =>
        client.ReadAsync<ChatFileItem>(HttpMethod.Put, UploadFilePath(operationId, name),
            cancellationToken, new UploadContent(source, UploadFileType, progress));

    /// <summary>从站内文件接口下载到当前流位置，返回写入的总字节数。失败时由调用方丢弃不完整的内容。</summary>
    public Task<long> DownloadFileToAsync(string mediaId, string messageId, Stream destination,
        IProgress<long>? progress = null, CancellationToken cancellationToken = default) =>
        client.DownloadToAsync(DownloadFilePath(mediaId, messageId), DownloadFileType,
            destination, progress, cancellationToken);

    private sealed class UploadContent : HttpContent
    {
        private readonly Stream source;
        private readonly long limit;
        private readonly long? remaining;
        private readonly IProgress<long>? progress;

        public UploadContent(Stream source, string mime, IProgress<long>? progress, long limit = long.MaxValue)
        {
            ArgumentNullException.ThrowIfNull(source);
            if (!source.CanRead) throw new ArgumentException("上传流不可读。", nameof(source));
            this.source = source;
            this.limit = limit;
            this.progress = progress;
            if (source.CanSeek)
            {
                remaining = source.Length - source.Position;
                if (remaining <= 0) throw new ArgumentException("请选择非空文件。", nameof(source));
                if (remaining > limit) throw new ArgumentException("请选择 2 MiB 以内的图片。", nameof(source));
            }
            Headers.ContentType = new MediaTypeHeaderValue(mime);
        }

        protected override bool TryComputeLength(out long length)
        {
            length = remaining.GetValueOrDefault();
            return remaining.HasValue;
        }

        protected override Task SerializeToStreamAsync(Stream stream, TransportContext? context) =>
            SerializeToStreamAsync(stream, context, CancellationToken.None);

        protected override Task SerializeToStreamAsync(Stream stream, TransportContext? context, CancellationToken ct) =>
            CopyFileAsync(source, stream, remaining, limit, progress, ct);
    }

    internal static async Task<long> CopyFileAsync(Stream source, Stream destination, long? expected, long limit,
        IProgress<long>? progress, CancellationToken cancellationToken)
    {
        if (expected > limit) throw new InvalidDataException("文件超出下载上限。");
        byte[] buffer = new byte[64 * 1024];
        long total = 0;
        while (true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            int count = await source.ReadAsync(buffer, cancellationToken).ConfigureAwait(false);
            if (count == 0) break;
            total += count;
            if (total > limit || total > expected) throw new InvalidDataException("文件超出预期大小。");
            await destination.WriteAsync(buffer.AsMemory(0, count), cancellationToken).ConfigureAwait(false);
            progress?.Report(total);
        }
        if (total == 0 || expected.HasValue && total != expected)
            throw new InvalidDataException("文件为空或内容不完整。");
        return total;
    }
}

public sealed partial class HolaClient
{
    internal async Task<long> DownloadToAsync(string path, string mime, Stream destination, IProgress<long>? progress,
        CancellationToken cancellationToken)
    {
        ArgumentNullException.ThrowIfNull(destination);
        if (!destination.CanWrite) throw new ArgumentException("下载流不可写。", nameof(destination));
        // ResponseHeadersRead ends HttpClient.Timeout at the headers. Keep the body transfer bounded too.
        using var timeout = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        timeout.CancelAfter(http.Timeout);
        using var response = await SendAsync(HttpMethod.Get, path, timeout.Token, null,
            HttpCompletionOption.ResponseHeadersRead).ConfigureAwait(false);
        Validate(response, mime);
        using var source = await response.Content.ReadAsStreamAsync(timeout.Token).ConfigureAwait(false);
        return await MediaClient.CopyFileAsync(source, destination, response.Content.Headers.ContentLength,
            http.MaxResponseContentBufferSize, progress, timeout.Token).ConfigureAwait(false);
    }
}
