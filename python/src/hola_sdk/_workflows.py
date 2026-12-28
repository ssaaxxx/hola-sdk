"""Helpers that keep the caller's transaction identifiers and confirmation data."""

from decimal import Decimal
import asyncio
from collections.abc import Callable, Coroutine, Iterator
from functools import wraps
import math
from random import uniform
import re
from threading import Event
import time
from typing import Any, Concatenate, Generic, ParamSpec, TypeVar

from . import models
from ._helpers import _fruit, _is_price
from ._transport import HolaTransportError, _cancel, _deadline, _pause, _remaining

_P = ParamSpec("_P")
_R = TypeVar("_R")
_T = TypeVar("_T", covariant=True)


class _AsyncResource(Generic[_T]):
    def __init__(self, resource: _T):
        self._sync = resource


async def _run(call: Callable[_P, _R], /, *args: _P.args, **kwargs: _P.kwargs) -> _R:
    event = Event()
    context = _cancel.set(event)
    try:
        # to_thread propagates the per-call context. Cancellation wakes sleeping
        # retries and prevents any following send after an in-flight upload.
        return await asyncio.to_thread(call, *args, **kwargs)
    except asyncio.CancelledError:
        event.set()
        raise
    finally:
        _cancel.reset(context)


def _async_method(method: Callable[Concatenate[_T, _P], _R]) -> Callable[
        Concatenate[_AsyncResource[_T], _P], Coroutine[Any, Any, _R]]:
    @wraps(method)
    async def invoke(self: _AsyncResource[_T], /, *args: _P.args, **kwargs: _P.kwargs) -> _R:
        return await _run(method, self._sync, *args, **kwargs)
    return invoke


def _statement_pages(fetch: Callable[..., models.FruitStatement], start: str, end: str,
                     direction: str | None, take: int | None = None) -> Iterator[list[models.FruitStatementItem]]:
    after = snapshot = None
    seen: set[str] = set()
    while True:
        page = fetch(start=start, end=end, direction=direction, after=after, snapshot=snapshot, take=take)
        revision = page.get("snapshot")
        items = page.get("items")
        after = page.get("nextCursor")
        if (not isinstance(revision, str) or not revision.strip()
                or snapshot is not None and revision != snapshot
                or not isinstance(items, list) or any(not isinstance(item, dict) for item in items)
                or "nextCursor" not in page
                or after is not None and (not isinstance(after, str) or not after.strip()
                                          or not items or after in seen)):
            raise HolaTransportError("账单快照或分页数据异常，请重新查询完整时段")
        yield items
        if after is None:
            break
        snapshot = revision
        seen.add(after)


def _payment_url(root: str, order: models.CollectionOrderView | models.CollectionResultOrder) -> str:
    code = order.get("code")
    if order.get("status") != "pending" or not isinstance(code, str) or not re.fullmatch("[0-9a-f]{32}", code):
        raise ValueError("请提供含有效收款码的待支付订单")
    return root + "/fruit/pay/" + code


def _payment_start(expected_amount: int | Decimal, timeout: float, poll_interval: float) -> float:
    if not _is_price(expected_amount):
        raise ValueError("expected_amount 需要整数或 Decimal，精确到 0.01 果果")
    if not math.isfinite(timeout) or timeout <= 0 or not math.isfinite(poll_interval) or poll_interval < 1:
        raise ValueError("timeout 必须为正数，poll_interval 至少为 1 秒")
    return time.monotonic()


def _terminal(order: models.CollectionOrderView | models.CollectionResultOrder, order_no: str, amount: int | Decimal) -> bool:
    if order.get("orderNo") != order_no or _fruit(order.get("amount"), "金额") != amount:
        raise HolaTransportError("收款回执与原订单号或金额不符，请核对原订单")
    if order.get("status") in ("paid", "expired", "disabled"):
        return True
    if order.get("status") != "pending":
        raise HolaTransportError("无法识别收款状态，请核对原订单")
    return False


def _poll_delay(start: float, interval: float, adaptive: bool) -> float:
    if not adaptive:
        return interval
    elapsed = time.monotonic() - start
    return (2 if elapsed < 10 else 4 if elapsed < 30 else 6) * uniform(0.9, 1.1)


def _wait_for_payment(fetch: Callable[[str], models.CollectionOrderView], order_no: str,
                      expected_amount: int | Decimal, timeout: float, poll_interval: float,
                      adaptive: bool = False) -> models.CollectionOrderView:
    start = _payment_start(expected_amount, timeout, poll_interval)
    limit = _deadline.set(start + timeout)
    try:
        while True:
            _remaining()
            order = fetch(order_no)
            _remaining()
            if _terminal(order, order_no, expected_amount):
                return order
            _pause(_poll_delay(start, poll_interval, adaptive))
    finally:
        _deadline.reset(limit)


async def _wait_async(fetch: Callable[[str], models.CollectionOrderView], order_no: str, expected_amount: int | Decimal,
                      timeout: float, poll_interval: float, adaptive: bool = False) -> models.CollectionOrderView:
    start = _payment_start(expected_amount, timeout, poll_interval)
    limit = _deadline.set(start + timeout)
    try:
        # A worker is needed only during HTTP. The event loop owns both the
        # polling timer and total timeout, including any executor queue time.
        async with asyncio.timeout(timeout):
            while True:
                order = await _run(fetch, order_no)
                _remaining()
                if _terminal(order, order_no, expected_amount):
                    return order
                await asyncio.sleep(_poll_delay(start, poll_interval, adaptive))
    except TimeoutError:
        raise TimeoutError("等待支付超时，请按原订单号继续核对状态") from None
    finally:
        _deadline.reset(limit)
