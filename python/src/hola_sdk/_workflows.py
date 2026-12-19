"""Helpers that keep the caller's transaction identifiers and confirmation data."""

import asyncio
from collections.abc import Callable, Coroutine, Iterator
from functools import wraps
import math
import re
from threading import Event
import time
from typing import Any, Concatenate, Generic, ParamSpec, TypeVar

from . import models
from ._helpers import _integer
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
                     direction: str | None) -> Iterator[list[models.FruitStatementItem]]:
    after = snapshot = None
    seen: set[str] = set()
    while True:
        page = fetch(start=start, end=end, direction=direction, after=after, snapshot=snapshot)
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


def _wait_for_payment(fetch: Callable[[str], models.CollectionOrderView], order_no: str,
                      expected_amount: int, timeout: float, poll_interval: float) -> models.CollectionOrderView:
    if type(expected_amount) is not int or expected_amount <= 0:
        raise ValueError("expected_amount 必须为正整数")
    if not math.isfinite(timeout) or timeout <= 0 or not math.isfinite(poll_interval) or poll_interval < 1:
        raise ValueError("timeout 必须为正数，poll_interval 至少为 1 秒")
    limit = _deadline.set(time.monotonic() + timeout)
    try:
        while True:
            _remaining()
            order = fetch(order_no)
            _remaining()
            if order.get("orderNo") != order_no or _integer(order.get("amount"), "金额") != expected_amount:
                raise HolaTransportError("收款回执与原订单号或金额不符，请核对原订单")
            if order.get("status") in ("paid", "expired", "disabled"):
                return order
            if order.get("status") != "pending":
                raise HolaTransportError("无法识别收款状态，请核对原订单")
            _pause(poll_interval)
    finally:
        _deadline.reset(limit)
