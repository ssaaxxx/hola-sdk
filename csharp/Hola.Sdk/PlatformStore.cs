using System.Runtime.CompilerServices;
using System.Text.Json;

namespace Hola.Sdk;

/// <summary>当前连接取得的商品报价。重新连接后请重新读取商品。</summary>
public sealed class StoreProduct
{
    internal object Session { get; }
    /// <summary>本应用内的商品编号。</summary>
    public string Sku { get; }
    /// <summary>商品名称。</summary>
    public string Name { get; }
    /// <summary>permanent 为永久商品，consumable 为消耗品。</summary>
    public string Kind { get; }
    /// <summary>单件所需的果果数。</summary>
    public int Price => checked((int)FruitAmounts.Whole(ExactPrice));
    /// <summary>以果果计的精确单价。</summary>
    public decimal ExactPrice { get; }
    /// <summary>商品版本，价格或内容变化后需重新确认。</summary>
    public string Revision { get; }

    internal StoreProduct(object session, string sku, string name, string kind, decimal price, string revision) =>
        (Session, Sku, Name, Kind, ExactPrice, Revision) = (session, sku, name, kind, price, revision);

    internal bool Matches(StoreProduct other) => Sku == other.Sku && Name == other.Name && Kind == other.Kind &&
        ExactPrice == other.ExactPrice && Revision == other.Revision;
}

/// <summary>已付款订单。按 OrderId 去重交付，消耗品交付后再确认消耗。</summary>
public sealed class StoreReceipt
{
    /// <summary>订单号。</summary>
    public string OrderId { get; }
    /// <summary>原购买操作编号，查询及确认消耗后仍为此编号。</summary>
    public string OperationId { get; }
    /// <summary>付款时的商品快照。</summary>
    public StoreProduct Product { get; }
    /// <summary>是否已确认消耗。</summary>
    public bool Consumed { get; }

    internal StoreReceipt(string orderId, string operationId, StoreProduct product, bool consumed) =>
        (OrderId, OperationId, Product, Consumed) = (orderId, operationId, product, consumed);
}

/// <summary>购买结果。只有用户明确未购买才返回空回执，结果不明会抛出异常。</summary>
public sealed record StorePurchase(string OperationId, StoreReceipt? Receipt)
{
    /// <summary>已取得与请求匹配的付款回执。仍需检查是否已交付或已消耗。</summary>
    public bool Paid => Receipt is not null;
}

/// <summary>仅通过当前授权的 Windows 桌面连接请求内购。不接受付款人、收款人和余额信息。</summary>
public sealed class PlatformStore
{
    // Bind quotes to a single authenticated connection without retaining the pipe in receipts.
    private readonly object session = new();
    private readonly PlatformPipe pipe;
    internal PlatformStore(PlatformPipe pipe) => this.pipe = pipe;

    /// <summary>按商品编号取得报价，不发起付款。</summary>
    public Task<StoreProduct> GetAsync(string sku, CancellationToken cancellationToken = default)
    {
        if (!ValidSku(sku)) throw new ArgumentException("请提供有效的内购商品编号。", nameof(sku));
        return pipe.StoreAsync("store_get", w => w.WriteString("sku", sku), root =>
        {
            if (root.EnumerateObject().Count() != 2) throw Invalid();
            var item = root.GetProperty("product");
            if (item.EnumerateObject().Count() != 5) throw Invalid();
            var product = Product(item);
            return product.Sku == sku ? product : throw Invalid();
        }, cancellationToken);
    }

    /// <summary>请用户在 Hola Chat 中确认购买一件商品。建议在调用前保存操作编号，取消等待不撤销扣款。</summary>
    public Task<StorePurchase> PurchaseAsync(StoreProduct product, string? operationId = null,
        CancellationToken cancellationToken = default)
    {
        EnsureSession(product);
        return WriteOperation.RunAsync(PlatformData.Operation(operationId), id =>
            pipe.StoreAsync("store_purchase", w =>
            {
                w.WriteString("sku", product.Sku);
                w.WriteString("revision", product.Revision);
                w.WriteNumber("price", product.ExactPrice);
                w.WriteString("operationId", id);
            }, root =>
            {
                var receipt = ReadReceipt(root);
                if (receipt != null && (receipt.OperationId != id || !receipt.Product.Matches(product))) throw Invalid();
                return new StorePurchase(id, receipt);
            }, cancellationToken));
    }

    /// <summary>按原购买操作编号查单。null 仅表示暂未查到已付订单，不能作为重新扣款的依据。</summary>
    public Task<StoreReceipt?> GetOrderAsync(string operationId, CancellationToken cancellationToken = default)
    {
        if (!PlatformProfile.ValidId(operationId)) throw new ArgumentException("购买操作编号无效。", nameof(operationId));
        return pipe.StoreAsync("store_order", w => w.WriteString("operationId", operationId), root =>
        {
            var row = ReadReceipt(root);
            return row == null || row.OperationId == operationId ? row : throw Invalid();
        }, cancellationToken);
    }

    /// <summary>按页遍历永久商品及未确认消耗的订单，从新到旧。中途失败时请保留已恢复的权益。</summary>
    public async IAsyncEnumerable<StoreReceipt> OwnedAsync([EnumeratorCancellation] CancellationToken cancellationToken = default)
    {
        var orders = new HashSet<string>(StringComparer.Ordinal);
        var operations = new HashSet<string>(StringComparer.Ordinal);
        var permanent = new HashSet<string>(StringComparer.Ordinal);
        var after = "";
        while (true)
        {
            var page = await pipe.StoreAsync("store_owned", w => w.WriteString("after", after), root =>
            {
                if (root.EnumerateObject().Count() != 3) throw Invalid();
                var items = root.GetProperty("items");
                var next = root.GetProperty("next").GetString();
                if (items.GetArrayLength() > 8) throw Invalid();
                var rows = items.EnumerateArray().Select(Receipt).ToArray();
                if (rows.Any(r => r.Consumed || !orders.Add(r.OrderId) || !operations.Add(r.OperationId) ||
                    r.Product.Kind == "permanent" && !permanent.Add(r.Product.Sku)) ||
                    next != null && (rows.Length == 0 || next != rows[^1].OrderId)) throw Invalid();
                return (rows, next);
            }, cancellationToken).ConfigureAwait(false);
            foreach (var receipt in page.rows)
            {
                cancellationToken.ThrowIfCancellationRequested();
                yield return receipt;
            }
            if (page.next == null) yield break;
            after = page.next;
        }
    }

    /// <summary>按订单确认消耗。交付去重后调用，使用独立于购买的操作编号。回执保留原购买编号。</summary>
    public Task<StoreReceipt> ConsumeAsync(StoreReceipt receipt, string? operationId = null,
        CancellationToken cancellationToken = default)
    {
        ArgumentNullException.ThrowIfNull(receipt);
        EnsureSession(receipt.Product);
        var op = PlatformData.Operation(operationId);
        if (receipt.Product.Kind != "consumable" || receipt.Consumed || !PlatformProfile.ValidId(receipt.OrderId) ||
            !PlatformProfile.ValidId(receipt.OperationId) || op == receipt.OperationId)
            throw new ArgumentException("请使用未消耗的消耗品回执和独立的消耗操作编号。");
        return WriteOperation.RunAsync(op, id => pipe.StoreAsync("store_consume", w =>
        {
            w.WriteString("orderId", receipt.OrderId);
            w.WriteString("operationId", id);
        }, root =>
        {
            var row = ReadReceipt(root);
            if (row is not { Consumed: true } || row.OrderId != receipt.OrderId || row.OperationId != receipt.OperationId ||
                !row.Product.Matches(receipt.Product)) throw Invalid();
            return row;
        }, cancellationToken));
    }

    private static HolaPlatformException Invalid() => new("invalid_response");
    internal static bool ValidSku(string? sku) => sku is { Length: <= 40 } && PlatformData.ValidKey(sku);

    private void EnsureSession(StoreProduct product)
    {
        if (product?.Session != session) throw new ArgumentException("请使用当前连接取得的商品或订单。", nameof(product));
    }

    private StoreProduct Product(JsonElement item)
    {
        var sku = item.GetProperty("sku").GetString();
        var name = item.GetProperty("name").GetString();
        var kind = item.GetProperty("kind").GetString();
        var revision = item.GetProperty("revision").GetString();
        if (!ValidSku(sku) || name is not { Length: > 0 and <= 40 } || kind is not ("permanent" or "consumable")
            || !PlatformProfile.ValidId(revision) || !item.GetProperty("price").TryGetDecimal(out var price)
            || price is < 0.01m or > 1_000_000 || price % 0.01m != 0) throw Invalid();
        try { PlatformActivity.CheckLine(name, 40); }
        catch (ArgumentException) { throw Invalid(); }
        return new(session, sku!, name, kind, price, revision);
    }

    private StoreReceipt Receipt(JsonElement item)
    {
        var order = item.GetProperty("orderId").GetString();
        var operation = item.GetProperty("operationId").GetString();
        var consumed = item.GetProperty("consumed").GetBoolean();
        var product = Product(item);
        if (item.EnumerateObject().Count() != 8 || !PlatformProfile.ValidId(order) ||
            !PlatformProfile.ValidId(operation) || consumed && product.Kind != "consumable") throw Invalid();
        return new(order, operation, product, consumed);
    }

    private StoreReceipt? ReadReceipt(JsonElement root)
    {
        if (root.EnumerateObject().Count() != 2) throw Invalid();
        var item = root.GetProperty("receipt");
        return item.ValueKind == JsonValueKind.Null ? null : Receipt(item);
    }
}
