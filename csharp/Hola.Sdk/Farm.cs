namespace Hola.Sdk;

/// <summary>读取本人的农场，通过快照执行操作。</summary>
public sealed class FarmOperations
{
    private readonly FarmClient farm;
    internal FarmOperations(FarmClient farm) => this.farm = farm;

    /// <summary>读取本人农场快照，绑定本次看到的规则版本。不会自动查询库存或重试写入。</summary>
    public async Task<FarmState> LoadAsync(CancellationToken cancellationToken = default)
    {
        var snapshot = await farm.GetAsync(cancellationToken: cancellationToken).ConfigureAwait(false);
        if (!snapshot.IsOwner || snapshot.Plots is null || snapshot.Plots.Any(plot => plot is null || plot.Slot <= 0))
            throw new InvalidDataException("无法确认本人的农场快照。");
        return new FarmState(farm, snapshot);
    }
}

/// <summary>一次农场操作的原编号与服务端回执。</summary>
public sealed record FarmReceipt(string OperationId, FarmResult Raw)
{
    /// <summary>操作是否成功。</summary>
    public bool Succeeded => Raw.Succeeded;
    /// <summary>服务端返回的结果说明。</summary>
    public string Message => Raw.Message;
}

/// <summary>本人农场在读取时的状态。写入不会修改快照，查看最新数据请重新加载。</summary>
public sealed class FarmState
{
    private readonly FarmClient farm;
    internal FarmState(FarmClient farm, FarmSnapshot snapshot)
    {
        this.farm = farm;
        Raw = snapshot;
        Plots = snapshot.Plots.Select(plot => new FarmPlot(this, plot)).ToArray();
    }

    /// <summary>原始农场快照。</summary>
    public FarmSnapshot Raw { get; }
    /// <summary>当前规则版本。</summary>
    public long Version => Raw.Version;
    /// <summary>读取时的服务器时间。</summary>
    public DateTimeOffset ServerUtc => Raw.ServerUtc;
    /// <summary>全部地块，包含尚未解锁的地块。</summary>
    public IReadOnlyList<FarmPlot> Plots { get; }
    /// <summary>按地块编号取地块，编号从 1 开始。</summary>
    public FarmPlot Plot(long slot) => Plots.SingleOrDefault(plot => plot.Slot == slot)
        ?? throw new ArgumentOutOfRangeException(nameof(slot), "快照中不存在该地块。");

    /// <summary>查询一页库存，保留本次农场快照的规则版本。</summary>
    public async Task<FarmInventory> InventoryAsync(int page = 1, CancellationToken cancellationToken = default)
    {
        if (page is < 1 or > 10_000) throw new ArgumentOutOfRangeException(nameof(page));
        var inventory = await farm.GetInventoryAsync(page, cancellationToken).ConfigureAwait(false);
        if (inventory.Page != page || inventory.Seeds is null ||
            inventory.Seeds.Any(seed => seed is null || string.IsNullOrWhiteSpace(seed.Id) || seed.Crop is null))
            throw new InvalidDataException("库存页或种子批次信息异常。");
        return new FarmInventory(this, inventory);
    }

    /// <summary>一次请求浇灌本人农场中执行时符合条件的所有地块。</summary>
    public Task<FarmReceipt> WaterAllAsync(string? operationId = null, CancellationToken cancellationToken = default) =>
        ExecuteAsync(FarmAction.Water, [], null, operationId, cancellationToken);

    /// <summary>一次请求收获本人农场中执行时所有成熟作物。</summary>
    public Task<FarmReceipt> HarvestAllAsync(string? operationId = null, CancellationToken cancellationToken = default) =>
        ExecuteAsync(FarmAction.Harvest, [], null, operationId, cancellationToken);

    internal Task<FarmReceipt> ExecuteAsync(FarmAction action, long[] slots, string? itemId, string? operationId,
        CancellationToken cancellationToken) =>
        WriteOperation.RunAsync(operationId, async id =>
        {
            if (string.IsNullOrWhiteSpace(id) || id.Length is < 8 or > 80)
                throw new ArgumentException("农场操作编号长度须为 8～80。", nameof(operationId));
            var command = new FarmCommand
            {
                Action = action, Version = Version, OperationId = id, ItemId = itemId, Slots = slots
            };
            var result = await farm.ExecuteAsync(command, cancellationToken).ConfigureAwait(false);
            if (result.Message is null) throw new InvalidDataException("农场回执不完整，请按原编号核对。");
            return new FarmReceipt(id, result);
        });
}

/// <summary>一页库存。按需读取下一页，不自动扫描全部批次。</summary>
public sealed class FarmInventory
{
    internal FarmInventory(FarmState farm, FarmInventoryPage raw)
    {
        Raw = raw;
        Seeds = raw.Seeds.Select(seed => new SeedBatch(farm, seed)).ToArray();
    }

    /// <summary>含各类库存总数与果实分组的原始响应。</summary>
    public FarmInventoryPage Raw { get; }
    /// <summary>本页的种子批次。</summary>
    public IReadOnlyList<SeedBatch> Seeds { get; }
}

/// <summary>库存中的一个种子批次，播种时使用批次编号。</summary>
public sealed class SeedBatch
{
    private readonly FarmState farm;
    internal SeedBatch(FarmState farm, FarmInventoryPageSeedsItem raw) => (this.farm, Raw) = (farm, raw);

    /// <summary>原始批次。</summary>
    public FarmInventoryPageSeedsItem Raw { get; }
    /// <summary>种子批次编号。</summary>
    public string Id => Raw.Id;
    /// <summary>作物名称。</summary>
    public string? Name => Raw.Crop.Name;
    /// <summary>作物编码。</summary>
    public string? Code => Raw.Crop.Code;
    /// <summary>当前库存数量。</summary>
    public long Quantity => Raw.Quantity;

    /// <summary>在指定地块播种。一次请求使用同一批次，地块编号不得重复。</summary>
    public Task<FarmReceipt> PlantAsync(IEnumerable<long> slots, string? operationId = null,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(slots);
        long[] selected = slots.Take(17).ToArray();
        if (selected.Length is < 1 or > 16 || selected.Any(slot => slot is < 1 or > 16)
            || selected.Distinct().Count() != selected.Length)
            throw new ArgumentException("请选择编号为 1～16 的地块，至少一块且不得重复。", nameof(slots));
        return farm.ExecuteAsync(FarmAction.Plant, selected, Id, operationId, cancellationToken);
    }
}

/// <summary>一块地的快照，成熟与可浇水状态按本次响应内的服务器时间显示。</summary>
public sealed class FarmPlot
{
    private readonly FarmState farm;
    internal FarmPlot(FarmState farm, FarmSnapshotPlotsItem raw) => (this.farm, Raw) = (farm, raw);

    /// <summary>原始地块数据。</summary>
    public FarmSnapshotPlotsItem Raw { get; }
    /// <summary>地块编号。</summary>
    public long Slot => Raw.Slot;
    /// <summary>是否已解锁。</summary>
    public bool Unlocked => Raw.Unlocked;
    /// <summary>读取时地块上的作物季编号。</summary>
    public string? SeasonId => Raw.SeasonId;
    /// <summary>地块上是否有成熟作物。</summary>
    public bool IsMature => Raw.Unlocked && Raw.SeasonId is not null && Raw.MatureUtc <= farm.Raw.ServerUtc;
    /// <summary>当前作物是否尚未成熟且有可用浇水次数。</summary>
    public bool CanWater => Raw.Unlocked && Raw.SeasonId is not null && Raw.MatureUtc > farm.Raw.ServerUtc &&
        Raw.WaterCount < Raw.MaxWaters;

    /// <summary>仅为读取时看到的这一季作物浇水。</summary>
    public Task<FarmReceipt> WaterAsync(string? operationId = null, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(Raw.SeasonId)) throw new InvalidOperationException("当前地块缺少作物季编号。");
        return farm.ExecuteAsync(FarmAction.Water, [Slot], Raw.SeasonId, operationId, cancellationToken);
    }

    /// <summary>收获指定地块执行时的成熟作物。</summary>
    public Task<FarmReceipt> HarvestAsync(string? operationId = null, CancellationToken cancellationToken = default) =>
        farm.ExecuteAsync(FarmAction.Harvest, [Slot], null, operationId, cancellationToken);
}
