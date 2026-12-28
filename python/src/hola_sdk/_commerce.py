"""Read-only wallet rows and order handles bound to one account."""

from __future__ import annotations

from decimal import Decimal
import re
from collections.abc import AsyncIterator, Iterator, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from typing import Self

from . import client as _api, models
from ._helpers import _fruit, _is_price
from ._operations import _async_rows
from ._transport import HolaError, HolaTransportError
from ._workflows import _AsyncResource, _async_method, _run, _statement_pages, _terminal, _wait_async, _wait_for_payment


@dataclass(frozen=True, slots=True)
class Entry:
    id: str
    amount: int | Decimal
    balance_after: int | Decimal
    description: str
    created_at: str
    raw: models.FruitStatementItem = field(repr=False)


def _today() -> date:
    return datetime.now(timezone(timedelta(hours=8))).date()


@dataclass(frozen=True, slots=True)
class DailyTotals:
    date: date
    income: int | Decimal
    expense: int | Decimal


class Wallet:
    def __init__(self, resource: _api.Wallet):
        self._resource = resource

    def balance(self) -> int | Decimal:
        """只查余额，省略耕种和账单。"""
        return _fruit(self._resource.read_balance().get("balance"), "余额")

    def today(self) -> DailyTotals:
        """按北京时间查询今日收支合计，只读取账单第一页。"""
        day = _today()
        page = self._resource.get_statement(start=day.isoformat(), end=day.isoformat(), take=1)
        income = _fruit(page.get("income"), "收入")
        expense = _fruit(page.get("expense"), "支出")
        if income < 0 or expense < 0:
            raise HolaTransportError("今日收支合计异常，请重新查询")
        return DailyTotals(day, income, expense)

    def statement(self, *, days: int = 7, direction: str | None = None) -> Iterator[Entry]:
        """从今天算起，按北京时间逐页读取最近 days 天的流水。"""
        for page in _entries(self._resource, days, direction):
            yield from page


class AsyncWallet(_AsyncResource[Wallet]):
    balance = _async_method(Wallet.balance)
    today = _async_method(Wallet.today)

    async def statement(self, *, days: int = 7, direction: str | None = None) -> AsyncIterator[Entry]:
        async for item in _async_rows(_entries(self._sync._resource, days, direction)):
            yield item


def _entries(resource: _api.Wallet, days: int, direction: str | None) -> Iterator[list[Entry]]:
    today = _today()
    # The oldest allowed date is one day after last year's anniversary.
    prior = today.replace(year=today.year - 1, day=28 if (today.month, today.day) == (2, 29) else today.day)
    if type(days) is not int or not 1 <= days <= (today - prior).days:
        raise ValueError("days 须为正整数，日期范围限北京时间近一年")
    first = today - timedelta(days=days - 1)
    for page in _statement_pages(resource.get_statement, first.isoformat(), today.isoformat(), direction, take=100):
        try:
            yield [Entry(row["id"], _fruit(row.get("amount"), "金额"), _fruit(row.get("balanceAfter"), "余额"),
                         row["description"], row["createdAt"], row) for row in page]
        except KeyError as exc:
            raise HolaTransportError("账单缺少流水信息，请重新查询") from exc


_OrderData = models.CollectionResultOrder | models.CollectionOrderView


@dataclass(frozen=True, slots=True)
class _Order:
    order_no: str
    amount: int | Decimal
    purpose: str
    status: str
    payment_url: str | None = field(repr=False)
    raw: _OrderData = field(repr=False)
    _resource: _api.Collections = field(repr=False, compare=False)

    @property
    def is_paid(self) -> bool:
        return self.status == "paid"

    @classmethod
    def _load(cls, resource: _api.Collections, data: _OrderData, order_no: str, amount: int | Decimal,
              purpose: str | None = None) -> Self:
        terminal = _terminal(data, order_no, amount)
        actual = data.get("purpose")
        if not isinstance(actual, str) or not actual or purpose is not None and actual != purpose:
            raise HolaTransportError("收款用途不符，请核对原订单")
        try:
            url = None if terminal else resource.get_payment_url(data)
        except ValueError as exc:
            raise HolaTransportError("待支付订单缺少有效收款码，请核对原订单") from exc
        return cls(order_no, amount, actual, data["status"], url, data, resource)


class Order(_Order):
    def wait(self, *, timeout: float = 60, adaptive: bool = False) -> Order:
        """等待终态，返回新的订单快照。只有 is_paid 为真才表示已付款。"""
        if self.status != "pending":
            return self
        data = _wait_for_payment(self._resource.get_order, self.order_no, self.amount, timeout, 2, adaptive)
        return self._load(self._resource, data, self.order_no, self.amount, self.purpose)


class AsyncOrder(_Order):
    async def wait(self, *, timeout: float = 60, adaptive: bool = False) -> AsyncOrder:
        """异步等待终态。超时或取消后请按原单号核对。"""
        if self.status != "pending":
            return self
        data = await _wait_async(self._resource.get_order, self.order_no, self.amount, timeout, 2, adaptive)
        return self._load(self._resource, data, self.order_no, self.amount, self.purpose)


def _check_order(order_no: str, amount: int | Decimal) -> None:
    if not isinstance(order_no, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", order_no):
        raise ValueError("订单号须为 1～64 位 ASCII 字母、数字、短横线或下划线")
    if not _is_price(amount):
        raise ValueError("请使用整数或 Decimal 提供原订单金额，精确到 0.01 果果")


class Payments:
    def __init__(self, resource: _api.Collections):
        self._resource = resource

    def create(self, *, order_no: str, amount: int | Decimal, purpose: str) -> Order:
        """用已保存的业务订单号收款。不自动生成订单号或重试。"""
        _check_order(order_no, amount)
        if not purpose.strip():
            raise ValueError("请提供收款用途")
        result = self._resource.create_order(order_no=order_no, amount=amount, purpose=purpose.strip())
        if result.get("succeeded") is False:
            raise HolaError(result.get("message") or "创建收款单失败")
        data = result.get("order")
        if result.get("succeeded") is not True or not isinstance(data, dict):
            raise HolaTransportError("收款回执不完整，请核对原订单")
        return Order._load(self._resource, data, order_no, amount, purpose.strip())

    def get(self, order_no: str, *, expected_amount: int | Decimal) -> Order:
        _check_order(order_no, expected_amount)
        return Order._load(self._resource, self._resource.get_order(order_no), order_no, expected_amount)

    def get_many(self, expected_amounts: Mapping[str, int | Decimal]) -> dict[str, Order]:
        """一次核对 1～20 笔订单。按输入顺序返回，缺项、重复或金额不符时整批报错。"""
        if not isinstance(expected_amounts, Mapping) or not 1 <= len(expected_amounts) <= 20:
            raise ValueError("请传入 1～20 个订单号及其原金额")
        expected = dict(expected_amounts)
        for number, amount in expected.items():
            _check_order(number, amount)
        rows = self._resource.get_orders(order_nos=",".join(expected))
        result: dict[str, Order] = {}
        for row in rows:
            key = row.get("orderNo") if isinstance(row, dict) else None
            if not isinstance(key, str) or key not in expected or key in result:
                raise HolaTransportError("收款单重复或单号与请求不符，请核对原订单")
            result[key] = Order._load(self._resource, row, key, expected[key])
        if len(result) != len(expected):
            raise HolaTransportError("批量查单回执不完整，请核对原订单")
        return {key: result[key] for key in expected}


class AsyncPayments(_AsyncResource[Payments]):
    def _wrap(self, order: Order) -> AsyncOrder:
        return AsyncOrder(order.order_no, order.amount, order.purpose, order.status,
                          order.payment_url, order.raw, order._resource)

    async def create(self, *, order_no: str, amount: int | Decimal, purpose: str) -> AsyncOrder:
        return self._wrap(await _run(self._sync.create, order_no=order_no, amount=amount, purpose=purpose))

    async def get(self, order_no: str, *, expected_amount: int | Decimal) -> AsyncOrder:
        return self._wrap(await _run(self._sync.get, order_no, expected_amount=expected_amount))

    async def get_many(self, expected_amounts: Mapping[str, int | Decimal]) -> dict[str, AsyncOrder]:
        orders = await _run(self._sync.get_many, expected_amounts)
        return {key: self._wrap(order) for key, order in orders.items()}
