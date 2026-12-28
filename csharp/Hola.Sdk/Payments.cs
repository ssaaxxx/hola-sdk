namespace Hola.Sdk;

/// <summary>以已保存的业务订单号与金额为核对依据。</summary>
public sealed class PaymentOperations
{
    private readonly CollectionsClient collections;
    internal PaymentOperations(CollectionsClient collections) => this.collections = collections;

    private static void ValidateOrderNo(string orderNo)
    {
        if (orderNo is not { Length: >= 1 and <= 64 } ||
            orderNo.Any(c => !char.IsAsciiLetterOrDigit(c) && c is not ('_' or '-')))
            throw new ArgumentException("订单号限 1～64 位英文字母、数字、下划线或短横线。", nameof(orderNo));
    }

    /// <summary>创建或恢复同号同参订单。先保存业务订单号、金额和用途，失败后按原单号核对。</summary>
    public Task<PaymentOrder> CreateAsync(string orderNo, long amount, string purpose,
        CancellationToken cancellationToken = default) => CreateExactAsync(orderNo, amount, purpose, cancellationToken);

    /// <summary>按精确果果数量创建或恢复订单。</summary>
    public async Task<PaymentOrder> CreateExactAsync(string orderNo, decimal amount, string purpose,
        CancellationToken cancellationToken = default)
    {
        ValidateOrderNo(orderNo);
        ArgumentOutOfRangeException.ThrowIfNegativeOrZero(amount);
        ArgumentException.ThrowIfNullOrWhiteSpace(purpose);
        purpose = purpose.Trim();
        var result = await collections.CreateOrderExactAsync(orderNo, amount, purpose, cancellationToken).ConfigureAwait(false);
        if (!result.Succeeded) throw new InvalidOperationException(result.Message);
        if (result.Order is not { } order || order.Purpose != purpose)
            throw new InvalidDataException("收款回执缺失或用途不符，请按原单号核对。");
        return new PaymentOrder(collections, order, orderNo, amount);
    }

    /// <summary>按原单号查询并核对预期金额。可在进程重启后继续等待。</summary>
    public Task<PaymentOrder> GetAsync(string orderNo, long expectedAmount,
        CancellationToken cancellationToken = default) => GetExactAsync(orderNo, expectedAmount, cancellationToken);

    /// <summary>按订单号和精确金额核对回执。</summary>
    public async Task<PaymentOrder> GetExactAsync(string orderNo, decimal expectedAmount,
        CancellationToken cancellationToken = default)
    {
        ValidateOrderNo(orderNo);
        FruitAmounts.OrderAmount(expectedAmount);
        var order = await collections.GetOrderAsync(orderNo, cancellationToken).ConfigureAwait(false);
        return new PaymentOrder(collections, order, orderNo, expectedAmount);
    }

    /// <summary>一次核对 1～20 笔订单。按原单号传入预期金额。缺单、重复或回执不符时不返回部分结果。</summary>
    public Task<IReadOnlyDictionary<string, PaymentOrder>> GetManyAsync(
        IReadOnlyDictionary<string, long> expectedAmounts, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(expectedAmounts);
        if (expectedAmounts.Count is < 1 or > 20)
            throw new ArgumentOutOfRangeException(nameof(expectedAmounts));
        return GetManyExactAsync(expectedAmounts.ToDictionary(p => p.Key, p => (decimal)p.Value, StringComparer.Ordinal), cancellationToken);
    }

    /// <summary>批量核对订单，每笔金额精确到 0.01 果果。</summary>
    public async Task<IReadOnlyDictionary<string, PaymentOrder>> GetManyExactAsync(
        IReadOnlyDictionary<string, decimal> expectedAmounts, CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(expectedAmounts);
        if (expectedAmounts.Count is < 1 or > 20)
            throw new ArgumentOutOfRangeException(nameof(expectedAmounts), "每次请核对 1～20 笔订单。");
        // Keep exact order numbers and amounts stable across the await, regardless of the caller's comparer.
        var expected = new Dictionary<string, decimal>(expectedAmounts, StringComparer.Ordinal);
        foreach (var (orderNo, amount) in expected)
        {
            ValidateOrderNo(orderNo);
            FruitAmounts.OrderAmount(amount);
        }
        var rows = await collections.GetOrdersAsync(string.Join(',', expected.Keys), cancellationToken).ConfigureAwait(false);
        if (rows.Length != expected.Count)
            throw new InvalidDataException("收款回执数量不符，请按原订单号核对。");
        var received = new Dictionary<string, CollectionOrderView>(StringComparer.Ordinal);
        foreach (var row in rows)
        {
            if (row?.OrderNo is not { } number || !expected.ContainsKey(number) || !received.TryAdd(number, row))
                throw new InvalidDataException("收款回执的单号不符或重复，请按原订单号核对。");
        }
        return expected.ToDictionary(pair => pair.Key,
            pair => new PaymentOrder(collections, received[pair.Key], pair.Key, pair.Value), StringComparer.Ordinal);
    }
}

/// <summary>收款订单快照。仅 IsPaid 为 true 时可交付，按业务订单号防止重复交付。</summary>
public sealed class PaymentOrder
{
    private readonly CollectionsClient collections;
    internal PaymentOrder(CollectionsClient collections, CollectionOrderView order, string orderNo, decimal expectedAmount)
    {
        if (order.OrderNo != orderNo || order.ExactAmount != expectedAmount || string.IsNullOrWhiteSpace(order.Purpose) ||
            order.Status is not ("pending" or "paid" or "expired" or "disabled"))
            throw new InvalidDataException("收款回执与订单不符或状态未知，请核对原订单。");
        this.collections = collections;
        Raw = order;
        if (order.Status == "pending")
        {
            try { PaymentUrl = collections.GetPaymentUrl(order); }
            catch (ArgumentException ex) { throw new InvalidDataException("待支付订单缺少有效收款码，请核对原订单。", ex); }
        }
    }

    /// <summary>原始回执。</summary>
    public CollectionOrderView Raw { get; }
    /// <summary>业务订单号。</summary>
    public string OrderNo => Raw.OrderNo;
    /// <summary>果果金额。</summary>
    public long Amount => Raw.Amount;
    /// <summary>实际订单金额，精确到 0.01 果果。</summary>
    public decimal ExactAmount => Raw.ExactAmount;
    /// <summary>收款用途。</summary>
    public string Purpose => Raw.Purpose;
    /// <summary>订单状态。</summary>
    public string Status => Raw.Status;
    /// <summary>是否已支付。</summary>
    public bool IsPaid => Status == "paid";
    /// <summary>仅待支付时提供付款链接。</summary>
    public string? PaymentUrl { get; }

    /// <summary>等待至订单进入终态，返回新的快照。默认最多 60 秒，每 2 秒查询，adaptive 开启后按 2、4、6 秒分段，每次间隔随机浮动 10% 以内。</summary>
    public async Task<PaymentOrder> WaitAsync(TimeSpan? timeout = null, bool adaptive = false,
        CancellationToken cancellationToken = default)
    {
        cancellationToken.ThrowIfCancellationRequested();
        if (Status != "pending") return this;
        var result = await collections.PollAsync(OrderNo, ExactAmount, timeout, null, adaptive, cancellationToken).ConfigureAwait(false);
        if (result.Purpose != Purpose) throw new InvalidDataException("收款用途不符，请核对原订单。");
        return new PaymentOrder(collections, result, OrderNo, ExactAmount);
    }
}
