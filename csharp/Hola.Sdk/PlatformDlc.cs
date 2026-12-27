using System.Text.Json;

namespace Hola.Sdk;

/// <summary>当前应用的一项 DLC。状态由启动应用的 Hola Chat 提供。</summary>
/// <param name="Id">本应用内的 DLC 编号。</param>
/// <param name="Name">显示名称。</param>
/// <param name="Kind">unlock 为解锁型，resource 为独立资源包。</param>
/// <param name="Owned">当前账号持有该项权益。</param>
/// <param name="Installed">当前本体版本可以使用，含已生效的解锁型内容。</param>
/// <param name="InstallPath">可用资源包的绝对目录。其他情况为 null。</param>
public sealed record DlcItem(string Id, string Name, string Kind, bool Owned, bool Installed, string? InstallPath)
{
    /// <summary>输出状态摘要，不含本机路径。</summary>
    public override string ToString() => $"{Id} ({Kind}, owned={Owned}, installed={Installed})";
}

/// <summary>通过当前 Windows 应用中心连接只读查询 DLC。购买、安装及更新由玩家在应用中心操作。</summary>
public sealed class PlatformDlc
{
    private const int Limit = 50;
    private readonly PlatformPipe pipe;
    private readonly SemaphoreSlim pages = new(1, 1);
    // A capability hint prevents sending unknown commands to older hosts. Ownership is checked by the host.
    private readonly bool supported = Environment.GetEnvironmentVariable("HOLA_DLC_API") == "1";
    internal PlatformDlc(PlatformPipe pipe) => this.pipe = pipe;

    private void RequireSupport(CancellationToken token)
    {
        token.ThrowIfCancellationRequested();
        if (!supported) throw new HolaPlatformException("unsupported_version");
    }

    /// <summary>列出本应用的 DLC。任一页读取失败将抛出异常，请保留此前的完整结果。</summary>
    public async Task<IReadOnlyList<DlcItem>> ListAsync(CancellationToken cancellationToken = default)
    {
        RequireSupport(cancellationToken);
        // The host stores one pagination cursor per pipe. Let single lookups interleave.
        await pages.WaitAsync(cancellationToken).ConfigureAwait(false);
        try { return await ListPagesAsync(cancellationToken).ConfigureAwait(false); }
        finally { pages.Release(); }
    }

    private async Task<IReadOnlyList<DlcItem>> ListPagesAsync(CancellationToken cancellationToken)
    {
        var rows = new List<DlcItem>();
        string? after = null;
        do
        {
            after = await pipe.DlcAsync("dlc_list", writer => writer.WriteString("after", after), root =>
            {
                var items = root.GetProperty("items");
                var next = root.GetProperty("next").GetString();
                if (root.EnumerateObject().Count() != 3 || after != null && items.GetArrayLength() == 0
                    || rows.Count + items.GetArrayLength() > Limit) throw Invalid();
                foreach (var value in items.EnumerateArray())
                {
                    var row = Item(value);
                    if (rows.Count != 0 && string.CompareOrdinal(rows[^1].Id, row.Id) >= 0) throw Invalid();
                    rows.Add(row);
                }
                if (next != null && (items.GetArrayLength() == 0 || next != rows[^1].Id || rows.Count == Limit))
                    throw Invalid();
                return next;
            }, cancellationToken).ConfigureAwait(false);
        } while (after != null);
        return rows;
    }

    /// <summary>当前账号是否拥有该 DLC。未知编号返回 false。</summary>
    public async Task<bool> IsOwnedAsync(string dlcId, CancellationToken cancellationToken = default) =>
        (await GetAsync(dlcId, cancellationToken).ConfigureAwait(false))?.Owned == true;

    /// <summary>当前版本能否使用该 DLC，包含已生效的解锁型内容。</summary>
    public async Task<bool> IsInstalledAsync(string dlcId, CancellationToken cancellationToken = default) =>
        (await GetAsync(dlcId, cancellationToken).ConfigureAwait(false))?.Installed == true;

    /// <summary>可用资源包的绝对目录。其他情况返回 null，查询失败抛出异常。</summary>
    public async Task<string?> GetInstallPathAsync(string dlcId, CancellationToken cancellationToken = default) =>
        (await GetAsync(dlcId, cancellationToken).ConfigureAwait(false))?.InstallPath;

    private Task<DlcItem?> GetAsync(string dlcId, CancellationToken token)
    {
        if (!PlatformStore.ValidSku(dlcId)) throw new ArgumentException("请提供有效的 DLC 编号。", nameof(dlcId));
        RequireSupport(token);
        return pipe.DlcAsync<DlcItem?>("dlc_get", writer => writer.WriteString("id", dlcId), root =>
        {
            if (root.EnumerateObject().Count() != 2) throw Invalid();
            var value = root.GetProperty("item");
            if (value.ValueKind == JsonValueKind.Null) return null;
            var row = Item(value);
            return row.Id == dlcId ? row : throw Invalid();
        }, token);
    }

    private static HolaPlatformException Invalid() => new("invalid_response");

    private static bool ValidDirectory(string? path) => path is { Length: > 3 } && char.IsAsciiLetter(path[0]) &&
        path[1] == ':' && path[2] == '\\' && path[3..].Split('\\').All(part =>
            part.Length > 0 && part[^1] is not ('.' or ' ') && part.IndexOfAny(Path.GetInvalidFileNameChars()) < 0);

    private static DlcItem Item(JsonElement value)
    {
        var id = value.GetProperty("id").GetString();
        var name = value.GetProperty("name").GetString();
        var kind = value.GetProperty("kind").GetString();
        var owned = value.GetProperty("owned").GetBoolean();
        var installed = value.GetProperty("installed").GetBoolean();
        var path = value.GetProperty("installPath").GetString();
        if (value.EnumerateObject().Count() != 6 || !PlatformStore.ValidSku(id) || name is not { Length: > 0 and <= 40 }
            || kind is not ("unlock" or "resource") || installed && !owned
            || (installed && kind == "resource" ? !ValidDirectory(path) : path != null)) throw Invalid();
        try { PlatformActivity.CheckLine(name, 40); }
        catch (ArgumentException) { throw Invalid(); }
        return new(id!, name, kind, owned, installed, path);
    }
}
