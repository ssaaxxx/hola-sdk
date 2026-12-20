using System.Runtime.CompilerServices;
using System.Diagnostics;

namespace Hola.Sdk;

/// <summary>北京时间当天的果果收支合计，支出以正数表示。</summary>
public sealed record DailyTotals(DateOnly Date, long Income, long Expense);

/// <summary>余额与账单，日期使用北京时间。</summary>
public sealed class WalletOperations
{
    private readonly WalletClient wallet;
    internal WalletOperations(WalletClient wallet) => this.wallet = wallet;
    private static DateOnly Today => DateOnly.FromDateTime(DateTime.UtcNow.AddHours(8));

    /// <summary>通过余额专用接口读取果果数量。</summary>
    public async Task<long> BalanceAsync(CancellationToken cancellationToken = default) =>
        (await wallet.ReadBalanceAsync(cancellationToken).ConfigureAwait(false)).Balance;

    /// <summary>直接读取今天的收支合计，无需逐笔拉取流水。</summary>
    public async Task<DailyTotals> TodayAsync(CancellationToken cancellationToken = default)
    {
        var day = Today;
        var page = await wallet.GetStatementPageAsync(day, day, take: 1, cancellationToken: cancellationToken)
            .ConfigureAwait(false);
        if (page.Income < 0 || page.Expense < 0)
            throw new InvalidDataException("今日收支合计异常，请重新查询。");
        return new DailyTotals(day, page.Income, page.Expense);
    }

    /// <summary>从今天起向前取指定天数的账单，含今天，按北京时间计算。每页最多 100 条。</summary>
    public IAsyncEnumerable<FruitTransaction> StatementAsync(int days = 7, string? direction = null,
        CancellationToken cancellationToken = default)
    {
        var end = Today;
        if (days < 1 || days > end.DayNumber - end.AddYears(-1).DayNumber)
            throw new ArgumentOutOfRangeException(nameof(days), "请选择近一年内的账单。");
        return wallet.ReadStatementAsync(end.AddDays(1 - days), end, direction, 100, cancellationToken);
    }
}

public sealed partial class WalletClient
{
    /// <summary>读取一页账单，沿用站点的默认页大小。</summary>
    public Task<FruitStatement> GetStatementAsync(DateOnly start, DateOnly end, string? direction = null,
        string? after = null, string? snapshot = null, CancellationToken cancellationToken = default) =>
        GetStatementPageAsync(start, end, direction, after, snapshot, cancellationToken: cancellationToken);

    /// <summary>按需逐页读取指定日期内的流水，沿用第一页的账单快照。停止枚举即停止翻页。</summary>
    public IAsyncEnumerable<FruitTransaction> IterateStatementAsync(
        DateOnly start, DateOnly end, string? direction = null, CancellationToken cancellationToken = default) =>
        ReadStatementAsync(start, end, direction, null, cancellationToken);

    internal async IAsyncEnumerable<FruitTransaction> ReadStatementAsync(
        DateOnly start, DateOnly end, string? direction, int? take,
        [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        string? after = null;
        string? snapshot = null;
        var cursors = new HashSet<string>(StringComparer.Ordinal);
        do
        {
            var page = await GetStatementPageAsync(start, end, direction, after, snapshot, take, cancellationToken)
                .ConfigureAwait(false);
            snapshot ??= page.Snapshot;
            after = page.NextCursor;
            if (string.IsNullOrWhiteSpace(snapshot) || page.Snapshot != snapshot || page.Items is null ||
                page.Items.Any(item => item is null) || after is not null &&
                (string.IsNullOrWhiteSpace(after) || page.Items.Length == 0 || !cursors.Add(after)))
                throw new InvalidDataException("账单快照或分页数据异常，请重新查询完整时段。");

            foreach (var item in page.Items)
            {
                cancellationToken.ThrowIfCancellationRequested();
                yield return item;
            }
        } while (after is not null);
    }
}

public sealed partial class CollectionsClient
{
    /// <summary>从待支付订单生成本站付款链接，不发起请求。请将链接编码为二维码交给付款人。</summary>
    public string GetPaymentUrl(CollectionOrderView order)
    {
        ArgumentNullException.ThrowIfNull(order);
        if (order.Status != "pending" || order.Code is not { Length: 32 } || !order.Code.All(char.IsAsciiHexDigitLower))
            throw new ArgumentException("请提供含有效收款码的待支付订单。", nameof(order));
        return new Uri(client.BaseAddress, "fruit/pay/" + order.Code).AbsoluteUri;
    }

    /// <summary>按原单号查询至 paid、expired 或 disabled。每次核对单号和金额，只有 paid 才能交付。</summary>
    /// <param name="orderNo">业务系统中保存的原订单号。</param>
    /// <param name="expectedAmount">开单时保存的果果金额。</param>
    /// <param name="timeout">含查询耗时的总等待时间，默认 60 秒。超时只停止等待，不关闭订单。</param>
    /// <param name="pollInterval">收到待付状态到下一次查询的间隔，默认 2 秒。</param>
    /// <param name="cancellationToken">取消等待。</param>
    public Task<CollectionOrderView> WaitForPaymentAsync(string orderNo, long expectedAmount,
        TimeSpan? timeout = null, TimeSpan? pollInterval = null, CancellationToken cancellationToken = default) =>
        PollAsync(orderNo, expectedAmount, timeout, pollInterval, false, cancellationToken);

    internal async Task<CollectionOrderView> PollAsync(string orderNo, long expectedAmount,
        TimeSpan? timeout, TimeSpan? pollInterval, bool adaptive, CancellationToken cancellationToken)
    {
        var duration = timeout ?? TimeSpan.FromMinutes(1);
        var interval = pollInterval ?? TimeSpan.FromSeconds(2);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(expectedAmount);
        if (duration <= TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(timeout));
        if (interval < TimeSpan.FromSeconds(1)) throw new ArgumentOutOfRangeException(nameof(pollInterval));

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(duration);
        var start = Stopwatch.GetTimestamp();
        try
        {
            while (true)
            {
                var order = await GetOrderAsync(orderNo, deadline.Token).ConfigureAwait(false);
                deadline.Token.ThrowIfCancellationRequested();
                if (order.OrderNo != orderNo || order.Amount != expectedAmount)
                    throw new InvalidDataException("收款回执与原订单号或金额不符，请核对原订单。");
                if (order.Status is "paid" or "expired" or "disabled") return order;
                if (order.Status != "pending") throw new InvalidDataException("无法识别收款状态，请核对原订单。");
                if (adaptive)
                {
                    var seconds = Stopwatch.GetElapsedTime(start).TotalSeconds switch
                    {
                        < 10 => 2, < 30 => 4, _ => 6
                    };
                    // Stagger concurrent orders while preserving the default fixed interval.
                    interval = TimeSpan.FromSeconds(seconds * (0.9 + 0.2 * Random.Shared.NextDouble()));
                }
                await Task.Delay(interval, deadline.Token).ConfigureAwait(false);
            }
        }
        catch (OperationCanceledException) when (deadline.IsCancellationRequested && !cancellationToken.IsCancellationRequested)
        {
            throw new TimeoutException("等待支付超时，请按原订单号继续核对状态。");
        }
    }
}
