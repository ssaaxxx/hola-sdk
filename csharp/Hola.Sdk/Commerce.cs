using System.Runtime.CompilerServices;

namespace Hola.Sdk;

public sealed partial class WalletClient
{
    /// <summary>按需逐页读取指定日期内的流水，沿用第一页的账单快照。停止枚举即停止翻页。</summary>
    public async IAsyncEnumerable<FruitTransaction> IterateStatementAsync(
        DateOnly start, DateOnly end, string? direction = null,
        [EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        string? after = null;
        string? snapshot = null;
        var cursors = new HashSet<string>(StringComparer.Ordinal);
        do
        {
            var page = await GetStatementAsync(start, end, direction, after, snapshot, cancellationToken)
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
    public async Task<CollectionOrderView> WaitForPaymentAsync(string orderNo, long expectedAmount,
        TimeSpan? timeout = null, TimeSpan? pollInterval = null, CancellationToken cancellationToken = default)
    {
        var duration = timeout ?? TimeSpan.FromMinutes(1);
        var interval = pollInterval ?? TimeSpan.FromSeconds(2);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(expectedAmount);
        if (duration <= TimeSpan.Zero) throw new ArgumentOutOfRangeException(nameof(timeout));
        if (interval < TimeSpan.FromSeconds(1)) throw new ArgumentOutOfRangeException(nameof(pollInterval));

        using var deadline = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
        deadline.CancelAfter(duration);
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
                await Task.Delay(interval, deadline.Token).ConfigureAwait(false);
            }
        }
        catch (OperationCanceledException) when (deadline.IsCancellationRequested && !cancellationToken.IsCancellationRequested)
        {
            throw new TimeoutException("等待支付超时，请按原订单号继续核对状态。");
        }
    }
}
