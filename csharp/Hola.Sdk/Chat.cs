using System.Runtime.CompilerServices;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Text.Json.Serialization;

namespace Hola.Sdk;

/// <summary>按账号定位私聊对象，不使用昵称或模糊匹配。</summary>
public sealed class UserOperations
{
    private readonly HolaClient client;
    internal UserOperations(HolaClient client) => this.client = client;

    /// <summary>按完整登录名查找其他用户，区分大小写。未找到时站点返回 404。</summary>
    public async Task<ChatUser> FindAsync(string userName, CancellationToken cancellationToken = default)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(userName);
        if (userName.Length > 100 || userName.Contains('\0'))
            throw new ArgumentException("请提供有效的完整账号名，最多 100 个字符。", nameof(userName));
        var user = await client.Conversations.FindUserAsync(userName, cancellationToken).ConfigureAwait(false);
        if (user.UserName != userName || string.IsNullOrWhiteSpace(user.Id))
            throw new InvalidDataException("返回的联系人与指定账号不符。");
        return new ChatUser(client, user);
    }
}

/// <summary>已核对账号名的联系人。发送时使用查询所得的用户编号。</summary>
public sealed class ChatUser
{
    private readonly HolaClient client;
    internal ChatUser(HolaClient client, MessageUser raw) => (this.client, Raw) = (client, raw);
    /// <summary>用户快照。</summary>
    public MessageUser Raw { get; }
    /// <summary>用户编号。</summary>
    public string Id => Raw.Id;
    /// <summary>账号名。</summary>
    public string UserName => Raw.UserName;
    /// <summary>显示名。</summary>
    public string Name => Raw.Name;

    /// <summary>创建或打开与该用户的私聊，发送一条文字消息。</summary>
    public Task<SentMessage> SendAsync(string text, string? operationId = null, CancellationToken cancellationToken = default) =>
        WriteOperation.RunAsync(operationId, async id =>
        {
            Chat.ValidateText(text);
            MessagesClient.Id(id);
            var room = await client.Conversations.StartDirectAsync(Id, cancellationToken).ConfigureAwait(false);
            if (string.IsNullOrWhiteSpace(room.ConversationId))
                throw new InvalidDataException("未取得私聊编号，请核对目标账号。");
            return await SentMessage.SendTextAsync(client, room.ConversationId, text, id, null, null, cancellationToken)
                .ConfigureAwait(false);
        });
}

/// <summary>按会话编号或分页列表获取聊天对象。读取属性不会发起请求。</summary>
public sealed class ChatOperations
{
    private readonly HolaClient client;
    internal ChatOperations(HolaClient client) => this.client = client;

    /// <summary>仅读取会话身份。离群再加入后，请重新打开并确认待发内容。</summary>
    public async Task<Chat> OpenAsync(string conversationId, CancellationToken cancellationToken = default)
    {
        var room = await client.Conversations.GetSummaryAsync(conversationId, cancellationToken).ConfigureAwait(false);
        if (room.Id != conversationId) throw new InvalidDataException("取得的会话与指定编号不符。");
        return new Chat(client, room.Id, room.ViewerId, room.Name, room.Kind, room.JoinedSequence);
    }

    /// <summary>返回一页可直接操作的会话。每页 1～200 条，仅请求一次。</summary>
    public async Task<IReadOnlyList<Chat>> ListAsync(int take = 50, int skip = 0, CancellationToken cancellationToken = default)
    {
        if (take is < 1 or > 200) throw new ArgumentOutOfRangeException(nameof(take));
        ArgumentOutOfRangeException.ThrowIfNegative(skip);
        var rows = await client.Conversations.ListAsync(take, skip, cancellationToken).ConfigureAwait(false);
        if (rows.Length > take || rows.Any(row => row is null || row.ViewerId != rows[0].ViewerId))
            throw new InvalidDataException("会话列表与请求范围不符。");
        return Array.ConvertAll(rows, room =>
            new Chat(client, room.Id, room.ViewerId, room.Name, room.Kind, room.JoinedSequence));
    }
}

/// <summary>图片或文件的上传回执。只有对应的原始回执有值。</summary>
public sealed class UploadedMedia
{
    /// <summary>已上传的媒体编号。</summary>
    public string MediaId { get; }
    /// <summary>图片上传回执，含宽度和高度。</summary>
    public ChatMediaItem? Image { get; }
    /// <summary>文件上传回执，含文件名和字节数。</summary>
    public ChatFileItem? File { get; }
    internal UploadedMedia(ChatMediaItem image) => (MediaId, Image) = (image.MediaId, image);
    internal UploadedMedia(ChatFileItem file) => (MediaId, File) = (file.MediaId, file);
}

/// <summary>已确认持久化的消息。重复发送时可用原操作编号及消息编号核对。</summary>
public sealed class SentMessage
{
    /// <summary>原始发送回执。</summary>
    public ChatReceipt Raw { get; }
    /// <summary>实际写入的会话编号。</summary>
    public string ConversationId => Raw.ConversationId;
    /// <summary>本次发送的操作编号。</summary>
    public string OperationId => Raw.OperationId;
    /// <summary>已写入的消息编号。</summary>
    public string MessageId => Raw.MessageId;
    /// <summary>消息在会话中的序号。</summary>
    public long Sequence => Raw.Sequence;
    /// <summary>仅本次上传并发送了图片或文件时存在。</summary>
    public UploadedMedia? Media { get; }
    /// <summary>本次上传的操作编号，未上传时为空。</summary>
    public string? UploadOperationId { get; }

    internal SentMessage(ChatReceipt receipt, string conversationId, string operationId, UploadedMedia? media = null,
        string? uploadOperationId = null)
    {
        if (receipt.ConversationId != conversationId || receipt.OperationId != operationId ||
            string.IsNullOrWhiteSpace(receipt.MessageId) || receipt.Sequence <= 0)
            throw new InvalidDataException("发送结果与原请求不符，请按原编号核对。");
        (Raw, Media, UploadOperationId) = (receipt, media, uploadOperationId);
    }

    internal static async Task<SentMessage> SendTextAsync(HolaClient client, string conversationId, string text,
        string operationId, string? replyToMessageId, long? expectedJoin, CancellationToken cancellationToken)
    {
        var receipt = await client.Messages.SendAsync(conversationId, text, operationId, replyToMessageId,
            expectedJoin, cancellationToken).ConfigureAwait(false);
        return new SentMessage(receipt, conversationId, operationId);
    }
}

/// <summary>与当前客户端、会话和入群身份绑定的聊天。更换账号后请重新打开。</summary>
public sealed class Chat
{
    internal HolaClient Client { get; }
    /// <summary>会话编号。</summary>
    public string Id { get; }
    /// <summary>打开时的本人账号编号。</summary>
    public string ViewerId { get; }
    /// <summary>打开时的会话名称。</summary>
    public string Name { get; }
    /// <summary>私聊或群聊。</summary>
    public ConversationKind Kind { get; }
    /// <summary>是否为群聊。</summary>
    public bool IsGroup => Kind == ConversationKind.Group;
    /// <summary>打开时本人的入群序号。</summary>
    public long JoinedSequence { get; }
    internal long? ExpectedJoin => IsGroup ? JoinedSequence : null;

    internal Chat(HolaClient client, string id, string? viewerId, string name, ConversationKind kind, long? joinedSequence)
    {
        if (string.IsNullOrWhiteSpace(id) || string.IsNullOrWhiteSpace(viewerId) || joinedSequence is null or <= 0 ||
            !Enum.IsDefined(kind))
            throw new InvalidDataException("无法核实会话或当前账号，请确认站点支持返回本人编号。");
        (Client, Id, ViewerId, Name, Kind, JoinedSequence) = (client, id, viewerId, name, kind, joinedSequence.Value);
    }

    /// <summary>读取最新一条可见消息，暂无消息时返回 null。</summary>
    public async Task<ChatMessage?> LatestAsync(CancellationToken cancellationToken = default)
    {
        await foreach (var item in HistoryAsync(1, cancellationToken: cancellationToken).ConfigureAwait(false))
            return item;
        return null;
    }

    /// <summary>按需读取历史，默认从新到旧。指定 after 时按序号递增，只读该序号之后的消息。不会标记已读或下载附件。</summary>
    public async IAsyncEnumerable<ChatMessage> HistoryAsync(int limit = 50, long? after = null,
        [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        ArgumentOutOfRangeException.ThrowIfNegative(limit);
        if (after < 0) throw new ArgumentOutOfRangeException(nameof(after));
        long? before = null;
        while (limit > 0)
        {
            cancellationToken.ThrowIfCancellationRequested();
            var take = Math.Min(limit, 160);
            var page = await Client.Messages.GetTimelineAsync(Id, before: before, after: after, take: take,
                cancellationToken: cancellationToken).ConfigureAwait(false);
            if (page.JoinedSequence != JoinedSequence)
                throw new InvalidDataException("入群身份已变化，请重新打开会话。");
            var rows = page.Messages;
            if (rows is null || rows.Length > take || rows.Length == 0 && page.HasMore)
                throw new InvalidDataException("聊天记录分页异常。");
            var previous = after ?? 0;
            foreach (var row in rows)
            {
                if (row is null || string.IsNullOrWhiteSpace(row.Id) || row.Sequence <= previous ||
                    row.Sequence < JoinedSequence || row.Sequence >= before)
                    throw new InvalidDataException("聊天记录的范围或顺序异常。");
                previous = row.Sequence;
            }
            bool newer = after.HasValue;
            for (int index = 0; index < rows.Length; index++)
            {
                cancellationToken.ThrowIfCancellationRequested();
                yield return new ChatMessage(this, rows[newer ? index : rows.Length - 1 - index]);
            }
            if (!page.HasMore) yield break;
            limit -= rows.Length;
            if (newer) after = rows[^1].Sequence;
            else before = rows[0].Sequence;
        }
    }

    internal static void ValidateText(string text)
    {
        ArgumentException.ThrowIfNullOrWhiteSpace(text);
        if (text.Contains('\0') || text.Trim().Length > MessagesClient.TextLimit)
            throw new ArgumentException("消息须为 1～2000 个 UTF-16 代码单元。", nameof(text));
    }

    /// <summary>为文字消息一次性分配编号。需要跨进程恢复时，先保存 ExportJson 的返回值。</summary>
    public PreparedSend PrepareSend(string text, string? operationId = null, string? replyToMessageId = null)
    {
        var id = operationId ?? Guid.NewGuid().ToString("N");
        MessagesClient.ValidateTarget(Id, id, replyToMessageId, ExpectedJoin);
        ValidateText(text);
        return new PreparedSend(this, new SendDraft(Client.BaseAddress.AbsoluteUri.TrimEnd('/'), ViewerId, Id,
            JoinedSequence, text, id, replyToMessageId));
    }

    /// <summary>从同一账号的可信存储恢复文字消息。站点、账号、会话或入群身份变化时拒绝恢复。</summary>
    public PreparedSend RestoreSend(string json)
    {
        var draft = JsonSerializer.Deserialize(json, DraftJson.Default.SendDraft);
        if (draft is null || draft.Site != Client.BaseAddress.AbsoluteUri.TrimEnd('/') ||
            draft.ViewerId != ViewerId || draft.ConversationId != Id || draft.JoinedSequence != JoinedSequence ||
            draft.OperationId is null)
            throw new InvalidDataException("草稿与当前会话不符或缺少原操作编号。");
        return PrepareSend(draft.Text, draft.OperationId, draft.ReplyToMessageId);
    }

    /// <summary>发送文字并核对会话与操作编号。每次省略 operationId 的调用都是一次新操作。</summary>
    public Task<SentMessage> SendAsync(string text, string? operationId = null, string? replyToMessageId = null,
        CancellationToken cancellationToken = default) =>
        PrepareSend(text, operationId, replyToMessageId).SubmitAsync(cancellationToken);

    /// <summary>上传并发送图片。上传和发送分属两个去重范围，默认共用同一个编号。</summary>
    public Task<SentMessage> SendImageAsync(string file, string? caption = null, string? operationId = null,
        string? uploadOperationId = null, string? replyToMessageId = null, Action<ChatMediaItem>? onUploaded = null,
        IProgress<long>? progress = null, CancellationToken cancellationToken = default) =>
        SendMediaAsync("image", operationId, uploadOperationId, replyToMessageId, onUploaded,
            uploadId => Client.Messages.UploadImageAsync(file, uploadId, caption, progress, cancellationToken),
            item => new UploadedMedia(item), (mediaId, _) => MessagesClient.ImageData(mediaId, caption), cancellationToken);

    /// <summary>上传并发送文件。可通过 onUploaded 保存上传回执，随后用 Api.Messages.SendUploadedFileAsync 续发。</summary>
    public Task<SentMessage> SendFileAsync(string file, string? operationId = null,
        string? uploadOperationId = null, string? replyToMessageId = null, Action<ChatFileItem>? onUploaded = null,
        IProgress<long>? progress = null, CancellationToken cancellationToken = default) =>
        SendMediaAsync("file", operationId, uploadOperationId, replyToMessageId, onUploaded,
            uploadId => Client.Messages.UploadFileAsync(file, uploadId, progress, cancellationToken),
            item => new UploadedMedia(item), MessagesClient.FileData, cancellationToken);

    private Task<SentMessage> SendMediaAsync<T>(string kind, string? operationId, string? uploadOperationId,
        string? replyToMessageId, Action<T>? onUploaded, Func<string, Task<T>> upload,
        Func<T, UploadedMedia> receiptOf, Func<string, string, JsonObject> data, CancellationToken cancellationToken) =>
        WriteOperation.RunAsync(operationId, async id =>
        {
            MessagesClient.ValidateTarget(Id, id, replyToMessageId, ExpectedJoin);
            var uploadId = uploadOperationId ?? id;
            string? mediaId = null;
            try
            {
                var item = await upload(uploadId).ConfigureAwait(false);
                var media = receiptOf(item);
                mediaId = media.MediaId;
                onUploaded?.Invoke(item);
                cancellationToken.ThrowIfCancellationRequested();
                var card = MessagesClient.Card(Id, id, replyToMessageId, ExpectedJoin, kind, data(mediaId, uploadId));
                var receipt = await Client.Messages.DeliverAsync(Id, new() { Card = card }, cancellationToken)
                    .ConfigureAwait(false);
                return new SentMessage(receipt, Id, id, media, uploadId);
            }
            catch (Exception ex)
            {
                WriteOperation.RecordUpload(ex, uploadId, mediaId);
                throw;
            }
        });
}

internal sealed record SendDraft(string Site, string ViewerId, string ConversationId, long JoinedSequence, string Text,
    string OperationId, [property: JsonRequired] string? ReplyToMessageId);

[JsonSourceGenerationOptions(PropertyNamingPolicy = JsonKnownNamingPolicy.CamelCase)]
[JsonSerializable(typeof(SendDraft))]
internal partial class DraftJson : JsonSerializerContext { }

/// <summary>待发送文字及其原始操作编号。重复提交使用相同字段，客户端不会自动重放。</summary>
public sealed class PreparedSend
{
    private readonly Chat chat;
    private readonly SendDraft draft;
    internal PreparedSend(Chat chat, SendDraft draft) => (this.chat, this.draft) = (chat, draft);

    /// <summary>首次提交前即可保存该编号。</summary>
    public string OperationId => draft.OperationId;

    /// <summary>导出包含正文的草稿，不包含令牌。请按站点和账号安全存储，勿写入日志。</summary>
    public string ExportJson() => JsonSerializer.Serialize(draft, DraftJson.Default.SendDraft);

    /// <summary>提交一次，校验回执。结果未知时保留原草稿。</summary>
    public Task<SentMessage> SubmitAsync(CancellationToken cancellationToken = default) =>
        WriteOperation.RunAsync(OperationId, id => SentMessage.SendTextAsync(chat.Client, chat.Id, draft.Text, id,
            draft.ReplyToMessageId, chat.ExpectedJoin, cancellationToken));
}

/// <summary>消息发送者，系统消息可以没有账号。</summary>
public sealed record MessageSender(string? Id, string Name, string? AvatarKey);

/// <summary>当前会话中的一条消息。交互使用读取时的消息编号。</summary>
public sealed class ChatMessage
{
    private readonly Chat chat;
    internal ChatMessage(Chat chat, MessageItem item)
    {
        this.chat = chat;
        Raw = item;
        Sender = new(item.SenderId, item.SenderName, item.AvatarKey);
        Content = item.ParseContent();
    }

    /// <summary>原始响应，可读取引用、提及和回应。</summary>
    public MessageItem Raw { get; }
    /// <summary>消息编号。</summary>
    public string Id => Raw.Id;
    /// <summary>会话内的消息序号。</summary>
    public long Sequence => Raw.Sequence;
    /// <summary>消息正文或卡片摘要。</summary>
    public string Text => Raw.Body;
    /// <summary>发送者。</summary>
    public MessageSender Sender { get; }
    /// <summary>按种类和版本解读的内容。</summary>
    public MessageContent Content { get; }

    /// <summary>引用当前消息回复文字。</summary>
    public Task<SentMessage> ReplyAsync(string text, string? operationId = null, CancellationToken cancellationToken = default) =>
        chat.PrepareSend(text, operationId, Id).SubmitAsync(cancellationToken);

    /// <summary>添加回应。将 enabled 设为 false 可取消。</summary>
    public Task ReactAsync(string emoji, bool enabled = true, CancellationToken cancellationToken = default) =>
        chat.Client.Messages.SetReactionAsync(chat.Id, Id, emoji, enabled, cancellationToken);

    /// <summary>撤回本人消息，返回更新后的快照。</summary>
    public async Task<ChatMessage> RecallAsync(CancellationToken cancellationToken = default)
    {
        var recalled = await chat.Client.Messages.RecallAsync(chat.Id, Id, cancellationToken).ConfigureAwait(false);
        if (recalled.Id != Id || recalled.Sequence != Sequence)
            throw new InvalidDataException("撤回回执与原消息不符，请核对消息。");
        return new ChatMessage(chat, recalled);
    }

    /// <summary>转发至同一客户端打开的会话，核对新消息回执。图片与文件复用原媒体。</summary>
    public Task<SentMessage> ForwardAsync(Chat destination, string? operationId = null, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(destination);
        if (chat.Client != destination.Client) throw new ArgumentException("请使用同一客户端打开目标会话。", nameof(destination));
        if (Raw.RecalledAt is not null) throw new InvalidOperationException("已撤回的消息无法转发。");
        return WriteOperation.RunAsync(operationId, async id =>
        {
            MessagesClient.ValidateTarget(destination.Id, id, null, destination.ExpectedJoin);
            DeliverMessageRequest Card(string kind, JsonObject data) => new()
            {
                Card = MessagesClient.Card(destination.Id, id, null, destination.ExpectedJoin, kind, data)
            };
            var request = Content switch
            {
                TextContent => new DeliverMessageRequest
                {
                    Forward = new() { OperationId = id, SourceConversationId = chat.Id, MessageId = Id,
                        ExpectedJoinedSequence = destination.ExpectedJoin }
                },
                MediaContent media => Card("image", MessagesClient.ForwardImageData(Id, media.MediaId)),
                RichImageContent => Card("image", MessagesClient.ForwardImageData(Id, null)),
                FileContent file => Card("file", MessagesClient.ForwardFileData(Id, file.MediaId)),
                _ => throw new InvalidOperationException("此消息不支持直接转发。")
            };
            var receipt = await chat.Client.Messages.DeliverAsync(destination.Id, request, cancellationToken)
                .ConfigureAwait(false);
            return new SentMessage(receipt, destination.Id, id);
        });
    }
}
