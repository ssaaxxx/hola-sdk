using System.Text.Json;

namespace Hola.Sdk;

/// <summary>聊天消息内容，可通过模式匹配区分正文、已知卡片和未来扩展。</summary>
public abstract record MessageContent;

/// <summary>普通文字或者图文中的一段文字。</summary>
public sealed record TextContent(string Text) : MessageContent;

/// <summary>图片和表情共用的媒体信息，不含文件内容。</summary>
public abstract record MediaContent(string MediaId, int Width, int Height, DateTimeOffset ExpiresAt) : MessageContent;

/// <summary>图片及可选配文。</summary>
public sealed record ImageContent(string MediaId, int Width, int Height, DateTimeOffset ExpiresAt, string? Caption)
    : MediaContent(MediaId, Width, Height, ExpiresAt);

/// <summary>收藏表情。</summary>
public sealed record StickerContent(string MediaId, int Width, int Height, DateTimeOffset ExpiresAt)
    : MediaContent(MediaId, Width, Height, ExpiresAt);

/// <summary>保留原顺序的文字段与图片段。</summary>
public sealed record RichImageContent(IReadOnlyList<MessageContent> Parts) : MessageContent;

/// <summary>聊天文件。文件名仅供展示，保存时请自行指定路径。</summary>
public sealed record FileContent(string MediaId, string FileName, long Bytes, DateTimeOffset ExpiresAt) : MessageContent;

/// <summary>投票选项及当前得票。</summary>
public sealed record PollChoice(string Text, long Votes);

/// <summary>群投票。本人选择从 0 开始计数，未投票时为空。</summary>
public sealed record PollContent(string Question, DateTimeOffset ClosesUtc, IReadOnlyList<PollChoice> Options, int? MyOption)
    : MessageContent;

/// <summary>戳一戳。</summary>
public sealed record PatContent(string TargetUserId, string TargetName, string? Suffix, string? Effect) : MessageContent;

/// <summary>不支持的卡片类型、版本或内容。可继续显示消息摘要。</summary>
public sealed record UnknownContent(string Kind, long Version, JsonElement Data) : MessageContent;

/// <summary>在本地读取已收到的消息内容。</summary>
public static class MessageContentExtensions
{
    /// <summary>解析一条消息，不请求媒体或其他资源。遇到无法识别的卡片保留原始数据。</summary>
    public static MessageContent ParseContent(this MessageItem message)
    {
        ArgumentNullException.ThrowIfNull(message);
        if (message.Card is not { } card) return new TextContent(message.Body);
        var data = card.Data;
        try
        {
            switch (card.Kind, card.Version)
            {
                case ("image", 1):
                    return Image(data);
                case ("image", 2):
                    var parts = data.GetProperty("parts").EnumerateArray().Select(part =>
                        part.TryGetProperty("text", out _) && !part.TryGetProperty("mediaId", out _)
                            ? (MessageContent)new TextContent(Text(part, "text")) : Image(part)).ToArray();
                    if (!parts.Any(p => p is ImageContent)) break;
                    return new RichImageContent(parts);
                case ("sticker", 1):
                    return new StickerContent(Text(data, "mediaId"), data.GetProperty("width").GetInt32(),
                        data.GetProperty("height").GetInt32(), data.GetProperty("expiresAt").GetDateTimeOffset());
                case ("file", 1):
                    return new FileContent(Text(data, "mediaId"), Text(data, "fileName"), data.GetProperty("bytes").GetInt64(),
                        data.GetProperty("expiresAt").GetDateTimeOffset());
                case ("group.poll", 1):
                    var choices = data.GetProperty("options").EnumerateArray()
                        .Select(o => new PollChoice(Text(o, "text"), o.GetProperty("votes").GetInt64())).ToArray();
                    return new PollContent(Text(data, "question"), data.GetProperty("closesUtc").GetDateTimeOffset(),
                        choices, data.TryGetProperty("myOption", out var mine) && mine.ValueKind != JsonValueKind.Null
                            ? mine.GetInt32() : null);
                case ("group.pat", 1):
                    return new PatContent(Text(data, "targetUserId"), Text(data, "targetName"),
                        Optional(data, "suffix"), Optional(data, "effect"));
            }
        }
        catch (Exception error) when (error is KeyNotFoundException or InvalidOperationException or FormatException)
        {
            // A single incomplete card must not make the rest of the page inaccessible.
        }
        return new UnknownContent(card.Kind, card.Version, data);
    }

    private static ImageContent Image(JsonElement data) => new(Text(data, "mediaId"), data.GetProperty("width").GetInt32(),
        data.GetProperty("height").GetInt32(), data.GetProperty("expiresAt").GetDateTimeOffset(), Optional(data, "caption"));

    private static string Text(JsonElement data, string name) => data.GetProperty(name).GetString() ?? throw new FormatException();
    private static string? Optional(JsonElement data, string name) => data.TryGetProperty(name, out var value) ? value.GetString() : null;
}
