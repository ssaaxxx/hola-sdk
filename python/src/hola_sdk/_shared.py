"""Application-scoped, asynchronous sharing. Reads always recheck visibility."""

from __future__ import annotations

from concurrent.futures import Future
from copy import deepcopy
from dataclasses import dataclass, field
from datetime import datetime
import json
import random
from threading import Lock
import time

from ._operations import _async_write, _writing
from ._platform_data import _invalid, _key, _operation, _time, _valid_int, _valid_key
from ._session import _valid_id
from ._transport import HolaApiError, HolaPlatformError, _Transport, _remaining
from ._workflows import _AsyncResource, _async_method

_PATH = "/api/platform/shared/"
_VISIBILITY = ("private", "friends", "public")


@dataclass(frozen=True, slots=True)
class SharedReceipt:
    operation_id: str
    id: str
    version: str
    liked: bool | None


@dataclass(frozen=True, slots=True)
class SharedEntry:
    id: str
    version: str
    collection: str
    scene: str
    key: str
    visibility: str
    name: str
    mine: bool
    size: int
    updated_utc: datetime
    expires_utc: datetime | None
    likes: int
    liked: bool
    data: dict | None = field(repr=False)


@dataclass(frozen=True, slots=True)
class SharedPage:
    items: tuple[SharedEntry, ...]
    next: str | None
    refresh_after: int


def _cursor(value: object) -> bool:
    return isinstance(value, str) and value.isascii() and value.isdecimal() and 0 < len(value) <= 19 and int(value) > 0


class _Shared:
    def __init__(self, api: _Transport):
        self._api = api
        self._lock = Lock()
        self._pages: dict[str, dict[str, bytes]] = {}
        self._pending: dict[str, Future[SharedPage]] = {}
        self._resume = 0.0

    def _write(self, action: str, operation_id: str | None, **body: object) -> SharedReceipt:
        op = _operation(operation_id)
        with _writing(op):
            row = self._api._request("POST", _PATH + action, content_type="application/json",
                                     body={"operationId": op, **body})
            if (row.get("operationId") != op or not _valid_id(row.get("id")) or not _valid_id(row.get("version"))
                    or row.get("liked") is not body.get("liked")
                    or (action == "save" and row["version"] == body["expectedVersion"])
                    or (action != "save" and (row["id"] != body["id"] or row["version"] != body["expectedVersion"]))):
                raise _invalid()
            with self._lock:
                self._pages.clear()
                self._pending.clear()
            return SharedReceipt(op, row["id"], row["version"], row.get("liked"))

    def save(self, collection: str, scene: str, key: str, data: dict, *, visibility: str = "private", days: int = 7,
             expected_version: str = "", operation_id: str | None = None) -> SharedReceipt:
        """空版本只创建。更新需传原版本。days=0 使用长期名额。"""
        if (visibility not in _VISIBILITY or not _valid_int(days, 0, 30) or not isinstance(data, dict)
                or expected_version != "" and not _valid_id(expected_version)):
            raise ValueError("请检查可见范围、期限、JSON 对象和原版本")
        payload = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
        if len(payload) > (8192 if days else 262144):
            raise ValueError("共享内容超过大小限制")
        return self._write("save", operation_id, collection=_key(collection), scene=_key(scene), key=_key(key),
                           visibility=visibility, days=days, expectedVersion=expected_version, data=data)

    def delete(self, item_id: str, expected_version: str, *, operation_id: str | None = None) -> SharedReceipt:
        if not _valid_id(item_id) or not _valid_id(expected_version):
            raise ValueError("请检查条目编号和版本")
        return self._write("delete", operation_id, id=item_id, expectedVersion=expected_version)

    def like(self, item_id: str, expected_version: str, *, liked: bool = True,
             operation_id: str | None = None) -> SharedReceipt:
        if not _valid_id(item_id) or not _valid_id(expected_version) or type(liked) is not bool:
            raise ValueError("请检查条目编号、版本和点赞状态")
        return self._write("like", operation_id, id=item_id, expectedVersion=expected_version, liked=liked)

    def list(self, collection: str, scene: str, *, audience: str = "friends",
             after: str | None = None, limit: int = 20) -> SharedPage:
        return self._query("list", _key(collection), _key(scene), after, limit, audience)

    def sample(self, collection: str, scene: str, *, audience: str = "friends", limit: int = 10) -> SharedPage:
        return self._query("sample", _key(collection), _key(scene), None, limit, audience)

    def mine(self, *, collection: str | None = None, scene: str | None = None,
             after: str | None = None, limit: int = 20) -> SharedPage:
        return self._query("mine", collection, scene, after, limit)

    def feedback(self, *, collection: str | None = None, scene: str | None = None,
                 after: str | None = None, limit: int = 20) -> SharedPage:
        return self._query("feedback", collection, scene, after, limit)

    def get(self, item_id: str) -> SharedEntry:
        if not _valid_id(item_id):
            raise ValueError("请检查共享条目编号")
        return self._query("get", None, None, None, 1, item_id=item_id).items[0]

    def _query(self, mode: str, collection: str | None, scene: str | None, after: str | None, limit: int,
               audience: str = "friends", item_id: str | None = None) -> SharedPage:
        if (audience not in ("friends", "public", "all") or not _valid_int(limit, 1, 20)
                or after is not None and not _cursor(after)):
            raise ValueError("请检查共享范围、条数和分页位置")
        body = {"mode": mode, "collection": None if collection is None else _key(collection),
                "scene": None if scene is None else _key(scene), "after": after,
                "limit": limit, "audience": audience, "id": item_id}
        key = json.dumps(body)
        with self._lock:
            remaining = self._resume - time.monotonic()
            if remaining > 0:
                raise HolaPlatformError("rate_limited", "请稍后再读取共享空间", retry_after=int(remaining) + 1)
            pending = self._pending.get(key)
            if pending is None:
                self._pending[key] = task = Future[SharedPage]()
                cache = self._pages.get(key, {})
        if pending is not None:
            return deepcopy(pending.result(timeout=_remaining()))
        try:
            row = self._api._request("POST", _PATH + "query", content_type="application/json",
                                     body={**body, "known": list(cache)})
            rows, cursor = row.get("items"), row.get("next")
            if (not isinstance(rows, list) or len(rows) > limit or "next" not in row
                    or cursor is not None and (not _cursor(cursor) or cursor == after or mode in ("sample", "get") or not rows)
                    or item_id is not None and len(rows) != 1):
                raise _invalid()
            fresh: dict[str, bytes] = {}
            entries = []
            seen = set()
            for r in rows:
                if (not isinstance(r, dict) or not _valid_id(r.get("id")) or r["id"] in seen
                        or not _valid_id(r.get("version")) or r.get("visibility") not in _VISIBILITY
                        or any(not _valid_key(r.get(k)) for k in ("collection", "scene", "key"))
                        or not isinstance(r.get("name"), str) or not _valid_int(r.get("size"), 2, 262144)
                        or not _valid_int(r.get("likes")) or type(r.get("liked")) is not bool or type(r.get("mine")) is not bool
                        or item_id is not None and item_id != r["id"]
                        or collection is not None and collection != r["collection"] or scene is not None and scene != r["scene"]
                        or mode != "get" and r["mine"] != (mode in ("mine", "feedback"))
                        or mode in ("list", "sample") and (r["visibility"] == "private" or audience not in ("all", r["visibility"]))):
                    raise _invalid()
                seen.add(r["id"])
                tag = r["id"] + r["version"]
                data = r.get("data")
                if data is None and tag in cache:
                    data = json.loads(cache[tag])
                if data is not None:
                    if not isinstance(data, dict):
                        raise _invalid()
                    fresh[tag] = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).encode()
                elif item_id is not None:
                    raise _invalid()
                expiry = None if r.get("expiresUtc") is None else _time({"updatedUtc": r["expiresUtc"]})
                entries.append(SharedEntry(r["id"], r["version"], r["collection"], r["scene"], r["key"],
                                           r["visibility"], r["name"], r["mine"], r["size"], _time(r),
                                           expiry, r["likes"], r["liked"], data))
            result = SharedPage(tuple(entries), cursor, random.randint(60, 75))
            with self._lock:
                if self._pending.get(key) is task:
                    self._pages[key] = fresh
                    if len(self._pages) > 8:
                        self._pages.pop(next(iter(self._pages)))
            task.set_result(result)
            return deepcopy(result)
        except BaseException as error:
            if isinstance(error, HolaApiError) and error.status_code == 429:
                delay = error.retry_after or ""
                with self._lock:
                    self._resume = time.monotonic() + (int(delay) if delay.isdecimal() and len(delay) <= 4 else 60)
            task.set_exception(error)
            raise
        finally:
            with self._lock:
                if self._pending.get(key) is task:
                    del self._pending[key]


class _AsyncShared(_AsyncResource[_Shared]):
    save = _async_write(_Shared.save)
    delete = _async_write(_Shared.delete)
    like = _async_write(_Shared.like)
    get = _async_method(_Shared.get)
    list = _async_method(_Shared.list)
    sample = _async_method(_Shared.sample)
    mine = _async_method(_Shared.mine)
    feedback = _async_method(_Shared.feedback)
