using System.Runtime.CompilerServices;

namespace Hola.Sdk;

/// <summary>获取未读通知及设置频道免打扰。</summary>
public sealed class NotificationOperations
{
    private readonly NotificationsClient notifications;
    internal NotificationOperations(NotificationsClient notifications) => this.notifications = notifications;

    /// <summary>按需遍历全部或指定频道的未读通知，包含免打扰频道。可在循环中等待 MarkAsReadAsync，其他设备并发修改时列表可能变化。</summary>
    public async IAsyncEnumerable<Notification> UnreadAsync(string? channel = null,
        [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        const int pageSize = 30;
        var seen = new HashSet<string>(StringComparer.Ordinal);
        int marked = 0;
        void OnMarked() => Interlocked.Increment(ref marked);
        while (true)
        {
            cancellationToken.ThrowIfCancellationRequested();
            // Confirmed reads remove items from this offset-based list. Revisit a partial page and skip overlaps.
            int page = (seen.Count - Volatile.Read(ref marked)) / pageSize + 1;
            if (page > 10_000) throw new InvalidDataException("已超出通知分页范围，请按频道重新查询。");
            var batch = new List<NotificationItem>(pageSize);
            bool more;
            for (var offset = 0; ; offset++)
            {
                var rows = await notifications.ListAsync(page + offset, true, channel, cancellationToken).ConfigureAwait(false);
                if (rows.Length > pageSize) throw new InvalidDataException("通知分页异常，请重新查询。");
                int previous = batch.Count;
                foreach (var row in rows)
                {
                    if (row is null || row.Read || string.IsNullOrWhiteSpace(row.Id))
                        throw new InvalidDataException("未读通知数据异常。");
                    if (seen.Add(row.Id)) batch.Add(row);
                }
                more = rows.Length == pageSize;
                if (more && previous == batch.Count) throw new InvalidDataException("通知分页异常，请重新查询。");
                // With 29 unmarked rows a single new item would cause one GET per acknowledgement.
                // Read at most one adjacent page before allowing the caller to shift the offset again.
                if (!more || offset != 0 || batch.Count == pageSize || page == 10_000) break;
            }
            foreach (var row in batch)
            {
                cancellationToken.ThrowIfCancellationRequested();
                yield return new Notification(notifications, row, OnMarked);
            }
            if (!more) yield break;
        }
    }

    /// <summary>为指定频道开启免打扰，传 false 恢复提醒。保留现有未读通知。</summary>
    public Task MuteAsync(string channel, bool muted = true, CancellationToken cancellationToken = default) =>
        notifications.SetMutedAsync(channel, muted, cancellationToken);
}

/// <summary>一条通知。读取属性不会标记已读。</summary>
public sealed class Notification
{
    private readonly NotificationsClient client;
    private Action? onMarked;
    internal Notification(NotificationsClient client, NotificationItem raw, Action onMarked)
        => (this.client, Raw, this.onMarked) = (client, raw, onMarked);

    /// <summary>读取时的原始快照。</summary>
    public NotificationItem Raw { get; }
    /// <summary>通知编号。</summary>
    public string Id => Raw.Id;
    /// <summary>通知标题。</summary>
    public string Title => Raw.Title;
    /// <summary>通知正文。</summary>
    public string Body => Raw.Body;

    /// <summary>仅标记这一条通知已读。</summary>
    public async Task MarkAsReadAsync(CancellationToken cancellationToken = default)
    {
        await client.MarkReadAsync(Id, cancellationToken).ConfigureAwait(false);
        Interlocked.Exchange(ref onMarked, null)?.Invoke();
    }
}
