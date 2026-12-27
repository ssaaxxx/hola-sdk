"""Short-lived platform credentials, kept in memory only for the current desktop session."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import re
from threading import Lock
import time
from typing import TYPE_CHECKING

from ._transport import HolaPlatformError, _remaining

if TYPE_CHECKING:
    from ._platform import _Pipe


_SCOPES = {"profile", "cloud.save", "achievements", "leaderboards", "friends", "shared", "shared.public"}
_KEY = re.compile(r"[a-z][a-z0-9_-]{0,47}")


def _valid_id(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{32}", value)) and value != "0" * 32


def _required_scope(method: str, path: str) -> str | None:
    if method == "POST" and path in {"/api/platform/shared/" + action for action in ("query", "save", "delete", "like")}:
        return "shared"
    if method == "POST" and path == "/api/platform/tickets":
        return "profile"
    if method == "GET":
        if path == "/api/platform/me":
            return "profile"
        if path == "/api/platform/friends":
            return "friends"
        if path == "/api/platform/cloud":
            return "cloud.save"
        if path == "/api/platform/achievements":
            return "achievements"
    prefix, _, key = path.rpartition("/")
    if _KEY.fullmatch(key):
        if prefix == "/api/platform/cloud" and method in ("GET", "PUT"):
            return "cloud.save"
        if prefix == "/api/platform/achievements" and method == "PUT":
            return "achievements"
        if prefix == "/api/platform/leaderboards" and method in ("GET", "POST"):
            return "leaderboards"
    return None


@dataclass(frozen=True, repr=False, slots=True)
class _Credentials:
    user_id: str
    name: str
    revision: str
    scope: str
    access: str
    renew_at: float


def _credentials(data: dict, client_id: str, previous: _Credentials | None = None) -> _Credentials:
    scope = data.get("scope")
    parts = scope.split(" ") if isinstance(scope, str) else []
    valid = (scope == "profile train.save" if client_id == "hola-train"
             else "profile" in parts and len(set(parts)) == len(parts) and set(parts) <= _SCOPES
             and ("shared.public" not in parts or "shared" in parts))
    token, expires = data.get("accessToken"), data.get("expiresIn")
    if (len(data) != 7 or not valid or not _valid_id(data.get("revision"))
            or not all(isinstance(data.get(k), str) and data[k].strip() for k in ("name", "userId"))
            or type(expires) is not int or not 0 < expires <= 300
            or not isinstance(token, str) or not re.fullmatch(r"hps_[A-Za-z0-9_-]{1,2044}", token)
            or previous is not None and (previous.scope != scope or previous.user_id != data["userId"]
                                         or previous.revision != data["revision"] or previous.access == token)):
        raise HolaPlatformError("invalid_response", "应用会话响应无效，请从应用中心重新启动")
    return _Credentials(data["userId"], data["name"], data["revision"], scope, token,
                        time.monotonic() + expires - 30)


class _Session:
    def __init__(self, pipe: _Pipe, client_id: str, credentials: _Credentials):
        self._pipe = pipe
        self.client_id = client_id
        self._scopes = frozenset(credentials.scope.split())
        self._credentials: _Credentials | None = credentials
        self._lock = Lock()
        self.user_id = credentials.user_id
        self.name = credentials.name

    def forget(self, *, wait: bool = True) -> bool:
        closed = self._pipe.close(wait=wait)
        if not self._lock.acquire(blocking=wait):
            return False
        try:
            self._credentials = None
            return closed
        finally:
            self._lock.release()

    def check_route(self, method: str, path: str) -> None:
        if _required_scope(method, path) not in self._scopes:
            raise HolaPlatformError("insufficient_scope", "当前应用会话不允许此操作")

    @contextmanager
    def access(self) -> Iterator[str]:
        # Serialize renewal, not the HTTP reads. Retire the pipe on any invalid response.
        while not self._lock.acquire(timeout=0.1):
            _remaining()
        try:
            _remaining()
            current = self._credentials
            if current is None or not self._pipe.connected:
                raise HolaPlatformError("desktop_disconnected", "与 Hola Chat 的连接已断开")
            if current.renew_at <= time.monotonic():
                with self._pipe.exchange("renew", timeout=60) as reply:
                    current = _credentials(reply, self.client_id, current)
                    self._credentials = current
                    self.name = current.name
        finally:
            self._lock.release()
        yield current.access
