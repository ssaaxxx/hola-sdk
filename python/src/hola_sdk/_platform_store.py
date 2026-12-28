"""Quotes, explicit desktop checkout and order recovery for one application connection."""

from __future__ import annotations

from decimal import Decimal
from collections.abc import AsyncIterator, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from ._helpers import _is_price
from ._session import _valid_id
from ._operations import _async_rows, _async_write, _writing
from ._platform_data import _operation, _valid_int, _valid_key
from ._transport import HolaPlatformError
from ._workflows import _AsyncResource, _async_method

if TYPE_CHECKING:
    from ._platform import _Pipe

_STORE_ERRORS = {
    "store_outcome_unknown": "内购结果未确认，请按原购买操作编号查单，不要自动重发。",
    "store_conflict": "请核对原订单和最新商品信息。",
    "store_unavailable": "暂时无法使用此应用的内购服务。",
}
_READ_SECONDS = 60
_CHECKOUT_SECONDS = 180


def _invalid() -> HolaPlatformError:
    return HolaPlatformError("invalid_response", "内购响应与商品或订单不符")


def _sku(value: object) -> bool:
    return isinstance(value, str) and len(value) <= 40 and _valid_key(value)


@contextmanager
def _write(op: str) -> Iterator[None]:
    with _writing(op):
        try:
            yield
        except HolaPlatformError as error:
            if error.code not in {"timeout", "desktop_disconnected", "invalid_response"}:
                raise
            raise HolaPlatformError("store_outcome_unknown", _STORE_ERRORS["store_outcome_unknown"]) from None


@dataclass(frozen=True, slots=True)
class StoreProduct:
    """当前连接下的报价。kind 为 permanent 或 consumable，price 以果果为单位。"""

    sku: str
    name: str
    kind: str
    price: int | Decimal
    revision: str
    _session: object = field(repr=False)


@dataclass(frozen=True, slots=True)
class StoreReceipt:
    """已付款订单和成交时的商品快照。operation_id 始终为原购买编号。"""

    order_id: str
    operation_id: str
    product: StoreProduct
    consumed: bool


@dataclass(frozen=True, slots=True)
class StorePurchase:
    """确认结果。用户取消购买时 receipt 为空，结果不明时会抛出异常。"""

    operation_id: str
    receipt: StoreReceipt | None

    @property
    def paid(self) -> bool:
        """取得匹配的付款回执。交付前仍须核对是否已交付或已消耗。"""
        return self.receipt is not None


class _Store:
    def __init__(self, pipe: _Pipe):
        self._pipe = pipe
        self._session = object()

    def _product(self, item: dict) -> StoreProduct:
        from ._platform import _check_line
        if (not _sku(item.get("sku")) or not item.get("name") or not _valid_id(item.get("revision"))
                or item.get("kind") not in ("permanent", "consumable")
                or not _is_price(item.get("price"))):
            raise _invalid()
        try:
            _check_line(item["name"], 40)
        except ValueError:
            raise _invalid() from None
        # Both the product catalog and desktop approval use UTF-16 code units.
        if len(item["name"].encode("utf-16-le")) > 40 * 2:
            raise _invalid()
        return StoreProduct(item["sku"], item["name"], item["kind"], item["price"], item["revision"], self._session)

    def _receipt(self, item: object) -> StoreReceipt:
        if (not isinstance(item, dict) or len(item) != 8 or not _valid_id(item.get("orderId"))
                or not _valid_id(item.get("operationId")) or type(item.get("consumed")) is not bool
                or item["consumed"] and item.get("kind") != "consumable"):
            raise _invalid()
        return StoreReceipt(item["orderId"], item["operationId"], self._product(item), item["consumed"])

    def _read_receipt(self, result: dict) -> StoreReceipt | None:
        if len(result) != 2 or "receipt" not in result:
            raise _invalid()
        return None if result["receipt"] is None else self._receipt(result["receipt"])

    def _ensure_session(self, product: StoreProduct) -> None:
        if not isinstance(product, StoreProduct) or product._session is not self._session:
            raise ValueError("请使用当前连接取得的商品或订单")

    def get(self, sku: str) -> StoreProduct:
        """按商品编号取得报价，不发起付款。"""
        if not _sku(sku):
            raise ValueError("请提供有效的内购商品编号")
        with self._pipe.exchange("store_get", timeout=_READ_SECONDS, sku=sku) as result:
            item = result.get("product")
            if len(result) != 2 or not isinstance(item, dict) or len(item) != 5 or item.get("sku") != sku:
                raise _invalid()
            return self._product(item)

    def purchase(self, product: StoreProduct, *, operation_id: str | None = None) -> StorePurchase:
        """请用户在 Hola Chat 确认购买。建议在调用前保存操作编号，取消等待不撤销扣款。"""
        self._ensure_session(product)
        op = _operation(operation_id)
        with _write(op), self._pipe.exchange(
                "store_purchase", timeout=_CHECKOUT_SECONDS, sku=product.sku,
                revision=product.revision, price=format(product.price, "f") if isinstance(product.price, Decimal) else product.price,
                operationId=op) as result:
            row = self._read_receipt(result)
            if row is not None and (row.operation_id != op or row.product != product):
                raise _invalid()
            return StorePurchase(op, row)

    def get_order(self, operation_id: str) -> StoreReceipt | None:
        """按原购买操作编号查询。None 仅表示暂未查到已付订单，不能作为重复付款的依据。"""
        if not _valid_id(operation_id):
            raise ValueError("购买操作编号无效")
        with self._pipe.exchange("store_order", timeout=_READ_SECONDS, operationId=operation_id) as result:
            row = self._read_receipt(result)
            if row is not None and row.operation_id != operation_id:
                raise _invalid()
            return row

    def _pages(self) -> Iterator[list[StoreReceipt]]:
        after = ""
        orders: set[str] = set()
        operations: set[str] = set()
        permanent: set[str] = set()
        while True:
            with self._pipe.exchange("store_owned", timeout=_READ_SECONDS, after=after) as result:
                items = result.get("items")
                if len(result) != 3 or "next" not in result or not isinstance(items, list) or len(items) > 8:
                    raise _invalid()
                rows = [self._receipt(item) for item in items]
                for row in rows:
                    if row.consumed or row.order_id in orders or row.operation_id in operations:
                        raise _invalid()
                    if row.product.kind == "permanent":
                        if row.product.sku in permanent:
                            raise _invalid()
                        permanent.add(row.product.sku)
                    orders.add(row.order_id)
                    operations.add(row.operation_id)
                cursor = result["next"]
                if cursor is not None and (not rows or cursor != rows[-1].order_id):
                    raise _invalid()
            yield rows
            if cursor is None:
                return
            after = cursor

    def owned(self) -> Iterator[StoreReceipt]:
        """按需遍历永久商品和未消耗的订单，从新到旧。中途失败时请保留已恢复的权益。"""
        for page in self._pages():
            yield from page

    def consume(self, receipt: StoreReceipt, *, operation_id: str | None = None) -> StoreReceipt:
        """交付去重后确认消耗。使用独立于购买的操作编号，返回回执保留原购买编号。"""
        if not isinstance(receipt, StoreReceipt):
            raise ValueError("请提供购买回执")
        self._ensure_session(receipt.product)
        op = _operation(operation_id)
        if (receipt.product.kind != "consumable" or receipt.consumed or not _valid_id(receipt.order_id)
                or not _valid_id(receipt.operation_id) or op == receipt.operation_id):
            raise ValueError("请使用未消耗的消耗品回执和独立的消耗操作编号")
        with _write(op), self._pipe.exchange(
                "store_consume", timeout=_READ_SECONDS, orderId=receipt.order_id, operationId=op) as result:
            row = self._read_receipt(result)
            if (row is None or not row.consumed or row.product != receipt.product
                    or row.order_id != receipt.order_id or row.operation_id != receipt.operation_id):
                raise _invalid()
            return row


class _AsyncStore(_AsyncResource[_Store]):
    get = _async_method(_Store.get)
    get_order = _async_method(_Store.get_order)
    purchase = _async_write(_Store.purchase)
    consume = _async_write(_Store.consume)

    def owned(self) -> AsyncIterator[StoreReceipt]:
        """异步遍历永久商品和未消耗的订单。"""
        return _async_rows(self._sync._pages())
