"""Common write context and notification iterators."""

from __future__ import annotations

from asyncio import CancelledError
from collections.abc import AsyncIterator, Callable, Coroutine, Iterator
from contextlib import contextmanager, suppress
from dataclasses import dataclass, field
from functools import wraps
from typing import Any, Concatenate, ParamSpec, TypeVar, cast
from uuid import uuid4

from . import models
from .client import Notifications as _NotificationApi
from ._transport import HolaTransportError
from ._workflows import _AsyncResource, _async_method, _run

_T = TypeVar("_T")
_P = ParamSpec("_P")
_R = TypeVar("_R")


def _number(operation_id: str | None) -> str:
    return uuid4().hex if operation_id is None else operation_id


def _annotate(error: BaseException, **fields: str | None) -> None:
    for name, value in fields.items():
        # Third-party callbacks may raise exceptions with read-only attributes.
        with suppress(AttributeError, TypeError):
            setattr(error, name, value)


@contextmanager
def _writing(operation_id: str) -> Iterator[None]:
    """Preserve the caller's original exception type, code and request identifier."""
    try:
        yield
    except (Exception, CancelledError) as error:
        _annotate(error, operation_id=operation_id)
        raise


def _async_write(method: Callable[Concatenate[_T, _P], _R], *, upload: bool = False) -> Callable[
        Concatenate[_AsyncResource[_T], _P], Coroutine[Any, Any, _R]]:
    """Allocate the operation ID before scheduling a write that can outlive cancellation."""
    @wraps(method)
    async def invoke(self: _AsyncResource[_T], /, *args: _P.args, **kwargs: _P.kwargs) -> _R:
        op = _number(cast(str | None, kwargs.get("operation_id")))
        kwargs["operation_id"] = op
        try:
            return await _run(method, self._sync, *args, **kwargs)
        except CancelledError as error:
            _annotate(error, operation_id=op)
            if upload:
                _annotate(error, upload_operation_id=cast(str | None, kwargs.get("upload_operation_id")) or op)
            raise
    return invoke


async def _async_rows(pages: Iterator[list[_T]]) -> AsyncIterator[_T]:
    # Cross the executor boundary once per fetched page, not once per row.
    while (page := await _run(next, pages, None)) is not None:
        for row in page:
            yield row


@dataclass(frozen=True, slots=True)
class Notification:
    id: str
    title: str
    body: str
    raw: models.NotificationItem = field(repr=False)
    _mark: Callable[[str], None] = field(repr=False, compare=False)

    def mark_as_read(self) -> None:
        self._mark(self.id)


class AsyncNotification(_AsyncResource[Notification]):
    @property
    def id(self) -> str:
        return self._sync.id

    @property
    def title(self) -> str:
        return self._sync.title

    @property
    def body(self) -> str:
        return self._sync.body

    @property
    def raw(self) -> models.NotificationItem:
        return self._sync.raw

    mark_as_read = _async_method(Notification.mark_as_read)


def _notice_pages(resource: _NotificationApi, channel: str | None) -> Iterator[list[Notification]]:
    # Marking items read shifts the unread-only offset, possibly across a page.
    # Calculate the next offset from still-unread records and skip overlaps.
    seen: set[str] = set()
    marked: set[str] = set()
    size, max_page = 30, 10_000

    def mark(notification_id: str) -> None:
        resource.mark_read(notification_id)
        marked.add(notification_id)

    def read(page: int) -> tuple[list[Notification], bool]:
        rows = resource.list(page=page, unread_only=True, channel=channel)
        if len(rows) > size:
            raise HolaTransportError("通知分页超出范围，请重新查询")
        fresh: list[Notification] = []
        for row in rows:
            if (not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip()
                    or row.get("read") is True or not isinstance(row.get("title"), str)
                    or not isinstance(row.get("body"), str)):
                raise HolaTransportError("未读通知数据不完整，请重新查询")
            if row["id"] not in seen:
                fresh.append(Notification(row["id"], row["title"], row["body"], row, mark))
                seen.add(row["id"])
        if not fresh and len(rows) == size:
            raise HolaTransportError("未读通知列表已变化，请重新查询")
        return fresh, len(rows) == size

    while True:
        page = 1 + (len(seen) - len(marked)) // size
        if page > max_page:
            raise HolaTransportError("已超出通知分页范围，请重新查询")
        fresh, full = read(page)
        if full and len(fresh) < size and page < max_page:
            # Otherwise, retaining 29 unread and marking each new item as read
            # causes a full first-page request for every single additional item.
            adjacent, full = read(page + 1)
            fresh.extend(adjacent)
        if fresh:
            yield fresh
        if not full:
            return


class Notifications:
    def __init__(self, resource: _NotificationApi):
        self._resource = resource

    def unread(self, *, channel: str | None = None) -> Iterator[Notification]:
        """遍历未读通知，允许在遍历时逐条标记已读。"""
        for page in _notice_pages(self._resource, channel):
            yield from page

    def mute(self, channel: str) -> None:
        self._resource.set_muted(channel, muted=True)

    def unmute(self, channel: str) -> None:
        self._resource.set_muted(channel, muted=False)


class AsyncNotifications(_AsyncResource[Notifications]):
    async def unread(self, *, channel: str | None = None) -> AsyncIterator[AsyncNotification]:
        async for notice in _async_rows(_notice_pages(self._sync._resource, channel)):
            yield AsyncNotification(notice)

    mute = _async_method(Notifications.mute)
    unmute = _async_method(Notifications.unmute)
