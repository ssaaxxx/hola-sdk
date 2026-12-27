using System.Text.Json.Serialization;

namespace Hola.Sdk;

/// <summary>双方在本应用中可见的好友。IsPlaying 只表示公开的本应用游玩状态。</summary>
public sealed record AppFriend(string Id, string Name, string Avatar, [property: JsonRequired] bool IsPlaying);

/// <summary>最多 40 位同玩好友。Next 为空表示已读完。</summary>
public sealed record FriendPage(IReadOnlyList<AppFriend> Items, string? Next);

/// <summary>查看同玩好友，在 Hola Chat 打开玩家主页。</summary>
public sealed class PlatformFriends
{
    internal const string Path = "api/platform/friends";
    private readonly HolaClient api;
    private readonly PlatformPipe pipe;
    private readonly string self;

    internal PlatformFriends(HolaClient api, PlatformPipe pipe, string self) =>
        (this.api, this.pipe, this.self) = (api, pipe, self);

    private static bool Valid(string? id) => id is { Length: > 0 and <= 450 } &&
        !string.IsNullOrWhiteSpace(id) && !id.Any(char.IsControl);

    private async Task<FriendPage> ReadAsync(string? after, string? userId, CancellationToken ct)
    {
        if (after != null && !Valid(after)) throw new ArgumentException("分页位置无效。", nameof(after));
        if (userId != null && !Valid(userId)) throw new ArgumentException("账号标识无效。", nameof(userId));
        var page = await api.ReadAsync<FriendPage>(HttpMethod.Get,
            Path + HolaClient.Query(("after", after), ("userId", userId)), ct).ConfigureAwait(false);
        var ids = new HashSet<string>(StringComparer.Ordinal);
        if (page.Items is null || page.Items.Count > (userId == null ? 40 : 1) ||
            page.Items.Any(r => r == null || !Valid(r.Id) || r.Id == self || r.Id == after || !ids.Add(r.Id) ||
                (userId != null && r.Id != userId) || !Valid(r.Name) || !Valid(r.Avatar)) ||
            page.Next != null && (page.Items.Count != 40 || page.Next != page.Items[^1].Id))
            throw PlatformData.Invalid();
        return page;
    }

    /// <summary>从首页或上一页的 Next 继续读取，列表变化导致 409 时从头读取。</summary>
    public Task<FriendPage> ListAsync(string? after = null, CancellationToken cancellationToken = default) =>
        ReadAsync(after, null, cancellationToken);

    /// <summary>查单个同玩好友。不可见或不是好友时返回 null。</summary>
    public async Task<AppFriend?> GetAsync(string userId, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(userId);
        return (await ReadAsync(null, userId, cancellationToken).ConfigureAwait(false)).Items.SingleOrDefault();
    }

    /// <summary>即时检查双方在本应用内是否可见。服务端奖励请独立核验。</summary>
    public async Task<bool> IsFriendAsync(string userId, CancellationToken cancellationToken = default) =>
        await GetAsync(userId, cancellationToken).ConfigureAwait(false) != null;

    /// <summary>请 Hola Chat 打开玩家主页。仅在用户点击时调用。</summary>
    public async Task<bool> OpenProfileAsync(string userId, CancellationToken cancellationToken = default) =>
        await IsFriendAsync(userId, cancellationToken).ConfigureAwait(false) &&
        await pipe.OpenProfileAsync(userId, cancellationToken).ConfigureAwait(false);
}
