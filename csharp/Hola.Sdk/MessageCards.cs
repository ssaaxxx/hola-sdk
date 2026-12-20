using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace Hola.Sdk;

/// <summary>图文中的一段。直接传入文字或一份图片上传回执，字符串一律按文字处理。</summary>
public readonly struct RichImagePart
{
    internal string? Text { get; }
    internal string? MediaId { get; }

    private RichImagePart(string? text, string? mediaId) => (Text, MediaId) = (text, mediaId);

    /// <summary>保留文字中的空白和换行。</summary>
    public static implicit operator RichImagePart(string text) => new(text, null);

    /// <summary>只发送上传回执的媒体 ID，尺寸由服务端核实。</summary>
    public static implicit operator RichImagePart(ChatMediaItem image) =>
        new(null, (image ?? throw new ArgumentNullException(nameof(image))).MediaId);
}

[JsonSerializable(typeof(JsonObject))]
internal partial class CardJson : JsonSerializerContext { }

public sealed partial class MessagesClient
{
    internal const int TextLimit = 2000;
    private const int ImageLimit = 9;

    internal static string Id(string value)
    {
        if (value is not { Length: 32 } || !value.All(char.IsAsciiHexDigitLower) || value.All(c => c == '0'))
            throw new ArgumentException("操作编号、媒体 ID 和来源消息 ID 须为非全零的 32 位小写十六进制。");
        return value;
    }

    // Validate the destination and operation before consuming the upload quota.
    internal static void ValidateTarget(string conversationId, string operationId, string? reply, long? joined)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(conversationId);
        HolaClient.Segment(conversationId);
        Id(operationId);
        if (reply is not null && (string.IsNullOrWhiteSpace(reply) || reply.Contains('\0')))
            throw new ArgumentException("请提供有效的引用消息 ID。", nameof(reply));
        if (joined is <= 0) throw new ArgumentOutOfRangeException(nameof(joined), "请提供确认时的正整数入群序号。");
    }

    private static void ValidateCaption(string? caption)
    {
        if (caption is not null && (caption.Contains('\0') || caption.Trim().Length is < 1 or > TextLimit))
            throw new ArgumentException("图片配文须为 1～2000 个 UTF-16 代码单元，无配文请省略。", nameof(caption));
    }

    private Task CardAsync(string conversationId, string operationId, string? reply, long? joined,
        string kind, JsonObject data, CancellationToken ct) =>
        SendCardAsync(conversationId, Card(conversationId, operationId, reply, joined, kind, data), ct);

    internal static SendCardRequest Card(string conversationId, string operationId, string? reply, long? joined,
        string kind, JsonObject data)
    {
        ValidateTarget(conversationId, operationId, reply, joined);
        return new()
        {
            Kind = kind,
            Data = JsonSerializer.SerializeToElement(data, CardJson.Default.JsonObject),
            OperationId = operationId,
            ReplyToMessageId = reply,
            ExpectedJoinedSequence = joined
        };
    }

    /// <summary>上传本地图片并发送。可用 onUploaded 保存回执，后续发送失败时用 SendUploadedImageAsync 续发。</summary>
    public async Task<ChatMediaItem> SendImageAsync(string conversationId, string file, string operationId,
        string? caption = null, string? uploadOperationId = null, Action<ChatMediaItem>? onUploaded = null,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, IProgress<long>? progress = null,
        CancellationToken cancellationToken = default)
    {
        ValidateTarget(conversationId, operationId, replyToMessageId, expectedJoinedSequence);
        var image = await UploadImageAsync(file, uploadOperationId ?? operationId, caption, progress, cancellationToken)
            .ConfigureAwait(false);
        onUploaded?.Invoke(image);
        cancellationToken.ThrowIfCancellationRequested();
        await SendUploadedImageAsync(conversationId, image.MediaId, operationId, caption, replyToMessageId,
            expectedJoinedSequence, cancellationToken).ConfigureAwait(false);
        return image;
    }

    internal async Task<ChatMediaItem> UploadImageAsync(string file, string uploadId, string? caption,
        IProgress<long>? progress, CancellationToken cancellationToken)
    {
        ValidateCaption(caption);
        Id(uploadId);
        ArgumentException.ThrowIfNullOrWhiteSpace(file);
        var mime = Path.GetExtension(file).ToLowerInvariant() switch
        {
            ".png" => "image/png",
            ".jpeg" or ".jpg" => "image/jpeg",
            ".gif" => "image/gif",
            ".webp" => "image/webp",
            _ => throw new ArgumentException("请选择 PNG、JPEG、GIF 或 WebP 图片。", nameof(file))
        };
        cancellationToken.ThrowIfCancellationRequested();
        ChatMediaItem image;
        await using (var stream = OpenFile(file))
        {
            image = await client.Media.UploadImageFromAsync(uploadId, stream, mime, progress, cancellationToken)
                .ConfigureAwait(false);
        }
        ValidateReceipt(image.MediaId);
        return image;
    }

    /// <summary>流式上传本地文件并发送。仅上传文件名，默认将发送编号同时用作独立上传范围内的编号。</summary>
    public async Task<ChatFileItem> SendFileAsync(string conversationId, string file, string operationId,
        string? uploadOperationId = null, Action<ChatFileItem>? onUploaded = null, IProgress<long>? progress = null,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, CancellationToken cancellationToken = default)
    {
        ValidateTarget(conversationId, operationId, replyToMessageId, expectedJoinedSequence);
        var uploadId = uploadOperationId ?? operationId;
        var item = await UploadFileAsync(file, uploadId, progress, cancellationToken).ConfigureAwait(false);
        onUploaded?.Invoke(item);
        cancellationToken.ThrowIfCancellationRequested();
        await SendUploadedFileAsync(conversationId, item.MediaId, uploadId, operationId, replyToMessageId,
            expectedJoinedSequence, cancellationToken).ConfigureAwait(false);
        return item;
    }

    internal async Task<ChatFileItem> UploadFileAsync(string file, string uploadId, IProgress<long>? progress,
        CancellationToken cancellationToken)
    {
        Id(uploadId);
        cancellationToken.ThrowIfCancellationRequested();
        ChatFileItem item;
        await using (var stream = OpenFile(file))
        {
            item = await client.Media.UploadFileFromAsync(uploadId, Path.GetFileName(file), stream, progress,
                cancellationToken).ConfigureAwait(false);
        }
        ValidateReceipt(item.MediaId);
        return item;
    }

    private static FileStream OpenFile(string file) =>
        new(file, FileMode.Open, FileAccess.Read, FileShare.Read, 4096, FileOptions.Asynchronous | FileOptions.SequentialScan);

    private static void ValidateReceipt(string mediaId)
    {
        try { Id(mediaId); }
        catch (ArgumentException ex) { throw new InvalidDataException("上传回执缺少有效媒体 ID，请先核对原上传。", ex); }
    }

    /// <summary>从本人有效上传回执发送单图，配文与图片属于同一条消息。</summary>
    public Task SendUploadedImageAsync(string conversationId, string mediaId, string operationId, string? caption = null,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, CancellationToken cancellationToken = default)
    {
        ValidateCaption(caption);
        return CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "image",
            ImageData(mediaId, caption), cancellationToken);
    }

    internal static JsonObject ImageData(string mediaId, string? caption)
    {
        var data = new JsonObject { ["mediaId"] = Id(mediaId) };
        if (caption is not null) data["caption"] = caption;
        return data;
    }

    /// <summary>按媒体 ID 和原上传编号发送文件，无需重传。</summary>
    public Task SendUploadedFileAsync(string conversationId, string mediaId, string uploadOperationId, string operationId,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, CancellationToken cancellationToken = default) =>
        CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "file",
            FileData(mediaId, uploadOperationId), cancellationToken);

    internal static JsonObject FileData(string mediaId, string uploadOperationId) =>
        new() { ["mediaId"] = Id(mediaId), ["uploadOperationId"] = Id(uploadOperationId) };

    /// <summary>发送本人收藏的表情。</summary>
    public Task SendStickerAsync(string conversationId, string mediaId, string operationId, string? replyToMessageId = null,
        long? expectedJoinedSequence = null, CancellationToken cancellationToken = default) =>
        CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "sticker",
            new() { ["mediaId"] = Id(mediaId) }, cancellationToken);

    /// <summary>发起群投票。期限 hours 可取 1、24 或 72。</summary>
    public Task SendPollAsync(string conversationId, string question, IEnumerable<string> options, string operationId,
        int hours = 24, string? replyToMessageId = null, long? expectedJoinedSequence = null,
        CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(question);
        var choices = options.Take(9).ToArray();
        if (hours is not (1 or 24 or 72) || question.Trim().Length > 100 || choices.Length is < 2 or > 8 ||
            choices.Any(x => string.IsNullOrWhiteSpace(x) || x.Trim().Length > 60))
            throw new ArgumentException("请提供有效的问题、2～8 个选项和 1、24 或 72 小时的时长。");
        var values = new JsonArray();
        foreach (var option in choices) values.Add((JsonNode)option);
        return CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "group.poll",
            new() { ["question"] = question, ["options"] = values, ["hours"] = hours }, cancellationToken);
    }

    /// <summary>按顺序传入文字和 1～9 份图片上传回执。相邻文字自动合并，保留空白和重复图片。</summary>
    public Task SendRichImageAsync(string conversationId, IEnumerable<RichImagePart> parts, string operationId,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(parts);
        var segments = new JsonArray();
        int images = 0, units = 0;
        var text = new System.Text.StringBuilder();
        void FlushText()
        {
            if (text.Length == 0) return;
            segments.Add(new JsonObject { ["text"] = text.ToString() });
            text.Clear();
        }

        foreach (var part in parts)
        {
            if (part.Text is { } value)
            {
                if (value.Length == 0 || value.Length > TextLimit - units)
                    throw new ArgumentException("文字段不能为空，总长最多 2000 个 UTF-16 代码单元。", nameof(parts));
                units += value.Length;
                text.Append(value);
            }
            else
            {
                if (++images > ImageLimit || part.MediaId is null)
                    throw new ArgumentException("请提供 1～9 份图片上传回执。", nameof(parts));
                FlushText();
                segments.Add(new JsonObject { ["mediaId"] = Id(part.MediaId) });
            }
        }
        if (images == 0) throw new ArgumentException("图文消息至少包含一张图片。", nameof(parts));
        FlushText();
        return CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "image",
            new() { ["parts"] = segments }, cancellationToken);
    }

    /// <summary>转发指定图片或表情。仅转发整条图文消息时省略 mediaId。</summary>
    public Task ForwardImageAsync(string conversationId, string sourceMessageId, string operationId, string? mediaId = null,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, CancellationToken cancellationToken = default)
    {
        return CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "image",
            ForwardImageData(sourceMessageId, mediaId), cancellationToken);
    }

    internal static JsonObject ForwardImageData(string sourceMessageId, string? mediaId)
    {
        var data = new JsonObject { ["sourceMessageId"] = Id(sourceMessageId) };
        if (mediaId is not null) data["mediaId"] = Id(mediaId);
        return data;
    }

    /// <summary>转发可见文件，复用原文件和到期时间。</summary>
    public Task ForwardFileAsync(string conversationId, string sourceMessageId, string operationId, string mediaId,
        string? replyToMessageId = null, long? expectedJoinedSequence = null, CancellationToken cancellationToken = default) =>
        CardAsync(conversationId, operationId, replyToMessageId, expectedJoinedSequence, "file",
            ForwardFileData(sourceMessageId, mediaId), cancellationToken);

    internal static JsonObject ForwardFileData(string sourceMessageId, string mediaId) =>
        new() { ["sourceMessageId"] = Id(sourceMessageId), ["mediaId"] = Id(mediaId) };
}
