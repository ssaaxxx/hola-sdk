"""Windows desktop application sessions. Connect only through the launching Hola Chat."""

from __future__ import annotations

from decimal import Decimal
import asyncio
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
import re
from threading import Event, Lock
import time
from typing import Self
import unicodedata

from ._session import _Session, _credentials, _valid_id
from ._platform_data import (
    _Friends, _AsyncFriends, _Achievements, _AsyncAchievements, _AsyncCloud, _AsyncLeaderboards, _Cloud, _Leaderboards,
)
from ._platform_dlc import _AsyncDlc, _Dlc
from ._platform_store import _AsyncStore, _Store, _STORE_ERRORS
from ._transport import HolaPlatformError, _Transport, _json_object, _remaining, _site, _validate_options
from ._shared import _Shared, _AsyncShared
from ._workflows import _AsyncResource, _async_method, _run
from .app import AsyncHolaApp, HolaApp, HolaIdentity

_LIMIT = 8192
_CONSENT_SECONDS = 180
# Initial activity also waits for the host to confirm the grant with the site.
_ACTIVATION_SECONDS = 60
_COMMAND_SECONDS = 5
_ERRORS = {
    "invalid_request": "桌面请求无效",
    "invalid_client": "应用未通过审核或编号无效",
    "site_mismatch": "应用站点与当前聊天站点不一致",
    "access_denied": "用户已取消授权",
    "login_required": "请先登录 Hola Chat",
    "temporarily_unavailable": "桌面授权暂时不可用",
    "already_connected": "当前应用已连接",
    "insufficient_scope": "应用未获得所需权限",
    "invalid_grant": "应用授权已失效",
    "unsupported_version": "当前客户端不支持此版本，请更新 Hola Chat",
}


def _invalid() -> HolaPlatformError:
    return HolaPlatformError("invalid_response", "桌面授权响应无效")


def _disconnected() -> HolaPlatformError:
    return HolaPlatformError("desktop_disconnected", "与 Hola Chat 的连接已断开")


def _unknown_share() -> HolaPlatformError:
    return HolaPlatformError("share_outcome_unknown", "无法确认分享结果，消息可能已送达。请先核对聊天记录，不要自动重发。")


def _name() -> str:
    import ctypes as c
    session = c.c_uint32()
    if not c.windll.kernel32.ProcessIdToSessionId(os.getpid(), c.byref(session)):
        raise OSError
    return rf"\\.\pipe\Hola.Apps.2.{session.value}"


def _same_owner(handle: int) -> bool:
    # Match NamedPipeClientStream's CurrentUserOnly check before sending any data.
    import ctypes as c
    advapi = c.windll.advapi32
    kernel = c.windll.kernel32
    token, owner, descriptor = c.c_void_p(), c.c_void_p(), c.c_void_p()
    if not advapi.OpenProcessToken(c.c_void_p(-1), 0x0008, c.byref(token)):  # TOKEN_QUERY
        return False
    try:
        size = c.c_uint32()
        advapi.GetTokenInformation(token, 1, None, 0, c.byref(size))  # TokenUser
        if not size.value:
            return False
        info = c.create_string_buffer(size.value)
        if not advapi.GetTokenInformation(token, 1, info, size, c.byref(size)):
            return False
        if advapi.GetSecurityInfo(c.c_void_p(handle), 1, 1, c.byref(owner), None, None, None, c.byref(descriptor)):
            return False
        user = c.c_void_p.from_buffer(info)
        return bool(owner.value and user.value and advapi.EqualSid(user, owner))
    finally:
        if descriptor.value:
            kernel.LocalFree(descriptor)
        kernel.CloseHandle(token)


class _Pipe:
    def __init__(self):
        if os.name != "nt":
            raise HolaPlatformError("unsupported_platform", "应用中心连接需要 Windows")
        import _winapi as win
        self._lock = Lock()
        self._stop = Event()
        self._handle: int | None = None
        try:
            # SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION. Do not grant impersonation.
            self._handle = win.CreateFile(_name(), win.GENERIC_READ | win.GENERIC_WRITE, 0, 0,
                                          win.OPEN_EXISTING, win.FILE_FLAG_OVERLAPPED | 0x110000, 0)
            if not _same_owner(self._handle):
                raise OSError
        except OSError:
            self.close()
            raise HolaPlatformError("desktop_unavailable", "请先打开并登录当前 Windows 用户的 Hola Chat") from None

    @property
    def connected(self) -> bool:
        return not self._stop.is_set() and self._handle is not None

    def _release(self) -> None:
        if self._handle is not None:
            import _winapi as win
            handle, self._handle = self._handle, None
            win.CloseHandle(handle)

    def close(self, *, wait: bool = True) -> bool:
        self._stop.set()
        if not self._lock.acquire(blocking=wait):
            return False
        try:
            self._release()
            return True
        finally:
            self._lock.release()

    def __del__(self):
        if getattr(self, "_handle", None) is not None:
            self._release()

    def _io(self, operation, deadline: float) -> int:
        import _winapi as win
        try:
            while True:
                _remaining()
                if self._stop.is_set():
                    raise _disconnected()
                left = deadline - time.monotonic()
                if left <= 0:
                    raise HolaPlatformError("timeout", "等待聊天客户端超时，请核对授权结果")
                status = win.WaitForSingleObject(operation.event, min(100, int(left * 1000) + 1))
                if status == win.WAIT_OBJECT_0:
                    break
                if status != win.WAIT_TIMEOUT:
                    raise OSError
        except BaseException:
            # Complete cancellation before releasing the handle and OVERLAPPED buffers.
            try:
                operation.cancel()
                operation.GetOverlappedResult(True)
            except OSError:
                pass
            raise
        count, error = operation.GetOverlappedResult(True)
        if error or not count:
            raise OSError
        return count

    def _read(self, length: int, deadline: float) -> bytes:
        import _winapi as win
        data = bytearray()
        while len(data) < length:
            operation, _ = win.ReadFile(self._handle, length - len(data), True)
            self._io(operation, deadline)
            data.extend(operation.getbuffer())
        return bytes(data)

    def request(self, kind: str, /, *, timeout: int = _COMMAND_SECONDS, **fields: object) -> dict:
        with self.exchange(kind, timeout=timeout, **fields) as result:
            return result

    @contextmanager
    def exchange(self, kind: str, /, *, timeout: int, **fields: object) -> Iterator[dict]:
        # The pipe has no sequence numbers. Verify the reply against the order
        # before allowing another exchange, and retire the pipe on mismatch.
        import _winapi as win
        body = json.dumps({"v": 2, "type": kind, **fields}, ensure_ascii=False).encode("utf-8")
        if len(body) > _LIMIT:
            raise ValueError("桌面请求过长")
        frame = len(body).to_bytes(4, "little") + body
        while not self._lock.acquire(timeout=0.1):
            _remaining()
        sharing = False
        try:
            if self._stop.is_set() or self._handle is None:
                raise _disconnected()
            _remaining()
            deadline = time.monotonic() + timeout
            sharing = kind == "share"
            operation, _ = win.WriteFile(self._handle, frame, True)
            if self._io(operation, deadline) != len(frame):
                raise OSError
            length = int.from_bytes(self._read(4, deadline), "little")
            if not 1 <= length <= _LIMIT:
                raise _invalid()
            raw = self._read(length, deadline)
            yield _response(raw, kind)
        except (OSError, HolaPlatformError) as error:
            if isinstance(error, HolaPlatformError) and error.code in {"store_conflict", "store_unavailable", "dlc_unavailable"}:
                raise
            self._release()
            if sharing and (isinstance(error, OSError) or error.code in ("timeout", "desktop_disconnected", "invalid_response")):
                raise _unknown_share() from None
            if isinstance(error, OSError):
                raise _disconnected() from None
            raise
        except BaseException:
            self._release()
            raise
        finally:
            self._lock.release()


def _response(raw: bytes, kind: str) -> dict:
    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_object,
                            parse_float=Decimal if kind.startswith("store_") else float)
    except (ValueError, RecursionError):
        raise _invalid() from None
    if not isinstance(result, dict) or type(result.get("v")) is not int or result["v"] != 2:
        raise _invalid()
    if "error" in result:
        error = result["error"]
        if len(result) == 2 and kind == "share" and error == "share_outcome_unknown":
            raise _unknown_share()
        if len(result) == 2 and kind in ("dlc_list", "dlc_get") and error == "dlc_unavailable":
            raise HolaPlatformError(error, "暂时无法核对 DLC，请稍后重试")
        if len(result) == 2 and kind.startswith("store_") and isinstance(error, str) and error in _STORE_ERRORS:
            raise HolaPlatformError(error, _STORE_ERRORS[error])
        if len(result) != 2 or not isinstance(error, str) or error not in _ERRORS:
            raise _invalid()
        raise HolaPlatformError(error, _ERRORS[error])
    if kind in ("connect", "renew"):
        # Session-specific identity and scope are checked under the same pipe lock.
        return result
    elif kind == "friend_profile":
        if len(result) != 2 or type(result.get("opened")) is not bool:
            raise _invalid()
    elif kind == "share":
        if len(result) != 2 or type(result.get("shared")) is not bool:
            raise _invalid()
    elif kind.startswith("store_") or kind in ("dlc_list", "dlc_get"):
        # Each command verifies its response against the request under the pipe lock.
        return result
    else:
        elapsed, total = result.get("elapsedSeconds"), result.get("totalSeconds")
        if (len(result) != 3 or type(elapsed) is not int or type(total) is not int
                or not 0 <= elapsed <= total < 2 ** 63):
            raise _invalid()
    return result


@dataclass(frozen=True, slots=True)
class HolaPlayStats:
    """本次连接、当前应用账号在本机累计的有效运行秒数。"""

    elapsed_seconds: int
    total_seconds: int


class _Stats:
    def __init__(self, pipe: _Pipe):
        self._pipe = pipe

    def get(self) -> HolaPlayStats:
        """读取有效运行时长，不改变动态或计时状态。"""
        data = self._pipe.request("stats")
        return HolaPlayStats(data["elapsedSeconds"], data["totalSeconds"])


def _check_line(text: str, limit: int) -> None:
    if (not isinstance(text, str) or len(text) > limit or text != text.strip()
            or any(unicodedata.category(c) in {"Cc", "Cf", "Cs", "Zl", "Zp"} for c in text)):
        raise ValueError(f"请提供不超过 {limit} 个字符且首尾无空白的单行文本")


class _Activity:
    def __init__(self, pipe: _Pipe):
        self._pipe = pipe

    def set(self, detail: str) -> None:
        """开始或继续计时并设置动态。空串恢复默认动态。"""
        _check_line(detail, 48)
        self._pipe.request("activity", active=True, detail=detail)

    def pause(self) -> None:
        """暂停计时并清除动态。"""
        self._pipe.request("activity", active=False, detail="")

    def resume(self) -> None:
        """继续计时并使用默认动态。"""
        self.set("")


class _Share:
    def __init__(self, pipe: _Pipe):
        self._pipe = pipe

    def _request(self, kind: str, text: str) -> bool:
        _check_line(text, 120)
        if not text and kind != "app":
            raise ValueError("邀请或战绩内容不能为空")
        if "://" in text or "www." in text.lower():
            raise ValueError("分享内容不能包含链接")
        return self._pipe.request("share", kind=kind, text=text, timeout=_CONSENT_SECONDS)["shared"]

    def app(self, text: str = "") -> bool:
        """由用户在 Hola Chat 内选择会话分享应用，取消返回 False。"""
        return self._request("app", text)

    def invite(self, text: str) -> bool:
        """请用户在 Hola Chat 内确认邀请内容和接收会话。"""
        return self._request("invite", text)

    def result(self, text: str) -> bool:
        """请用户在 Hola Chat 内确认战绩内容和接收会话。"""
        return self._request("result", text)


class _AsyncShare(_AsyncResource[_Share]):
    app = _async_method(_Share.app)
    invite = _async_method(_Share.invite)
    result = _async_method(_Share.result)


class _AsyncStats(_AsyncResource[_Stats]):
    get = _async_method(_Stats.get)


class _AsyncActivity(_AsyncResource[_Activity]):
    set = _async_method(_Activity.set)
    pause = _async_method(_Activity.pause)
    resume = _async_method(_Activity.resume)


class _Identity:
    def __init__(self, session: _Session):
        self._session = session

    @property
    def id(self) -> str:
        """当前账号的站点内标识，无需网络请求。"""
        return self._session.user_id

    @property
    def name(self) -> str:
        """最近一次确认的名称，无需网络请求。"""
        return self._session.name


def _server_ticket(api: _Transport, challenge: str) -> str:
    if not isinstance(challenge, str) or not re.fullmatch(r"[0-9a-f]{64}", challenge):
        raise ValueError("challenge 必须是应用服务器生成的 64 位小写十六进制随机值")
    reply = api._request("POST", "/api/platform/tickets", body={"challenge": challenge},
                         content_type="application/json")
    ticket = reply.get("ticket")
    expires = reply.get("expiresIn")
    if (not isinstance(ticket, str) or not re.fullmatch(r"hpi_[A-Za-z0-9_-]{1,2044}", ticket)
            or type(expires) is not int or expires != 60):
        raise HolaPlatformError("invalid_response", "登录票据响应无效")
    return ticket


class _User(_Identity):
    def __init__(self, app: HolaApp, session: _Session):
        super().__init__(session)
        self._app = app

    def get(self) -> HolaIdentity:
        """向站点核对当前账号标识和名称。"""
        return self._app.me()

    def get_server_ticket(self, challenge: str) -> str:
        """凭应用服务器的一次性挑战获取短时登录票据，仅供该服务器核验登录。"""
        return _server_ticket(self._app.api, challenge)


class _AsyncUser(_Identity):
    def __init__(self, app: AsyncHolaApp, session: _Session):
        super().__init__(session)
        self._app = app

    async def get(self) -> HolaIdentity:
        """向站点核对当前账号标识和名称。"""
        return await self._app.me()

    async def get_server_ticket(self, challenge: str) -> str:
        """凭应用服务器的一次性挑战获取短时登录票据，仅供该服务器核验登录。"""
        return await _run(_server_ticket, self._app.api._client, challenge)


def _connect(timeout: float | None, retries: int, asynchronous: bool):
    base_url = os.environ.get("HOLA_BASE_URL")
    client_id = os.environ.get("HOLA_CLIENT_ID")
    if not base_url or not client_id:
        raise HolaPlatformError("desktop_unavailable", "请从 Hola Chat 应用中心启动程序")
    _validate_options(timeout, retries)
    scheme, host, port, prefix = _site(base_url)
    if prefix or base_url.endswith("//"):
        raise ValueError("应用中心需要站点源地址")
    if client_id != "hola-train" and not (client_id.startswith("app-") and _valid_id(client_id[4:])):
        raise HolaPlatformError("invalid_client", "应用编号无效")
    authority = f"[{host}]" if ":" in host else host
    if port and port != (443 if scheme == "https" else 80):
        authority += f":{port}"
    origin = f"{scheme}://{authority}"
    _remaining()
    pipe = _Pipe()
    try:
        with pipe.exchange("connect", timeout=_CONSENT_SECONDS, site=origin, clientId=client_id) as reply:
            grant = _credentials(reply, client_id)
        pipe.request("activity", timeout=_ACTIVATION_SECONDS, active=True, detail="")
        _remaining()
        session = _Session(pipe, client_id, grant)
        app_type = AsyncHolaApp if asynchronous else HolaApp
        app = app_type(origin, grant.access, timeout=timeout, max_read_retries=retries)
        api = app.api._client if isinstance(app, AsyncHolaApp) else app.api
        api._session, api._token = session, ""
        return app, pipe, session
    except BaseException:
        pipe.close()
        raise


class HolaPlatform:
    """连接本机已登录的 Hola Chat，获得应用授权、动态和游玩统计。"""

    def __init__(self, app: HolaApp, pipe: _Pipe, session: _Session):
        self.app = app
        self.user = _User(app, session)
        self.activity = _Activity(pipe)
        self.stats = _Stats(pipe)
        self.share = _Share(pipe)
        self.friends = _Friends(app.api, pipe, self.user.id)
        self.store = _Store(pipe)
        self.dlc = _Dlc(pipe)
        self.cloud = _Cloud(app.api)
        self.shared = _Shared(app.api)
        self.achievements = _Achievements(app.api)
        self.leaderboards = _Leaderboards(app.api)
        self._session = session

    @classmethod
    def connect(cls, *, timeout: float | None = 60, max_read_retries: int = 0) -> Self:
        """连接启动应用的 Windows 版 Hola Chat。timeout 限制单次 HTTP 请求。"""
        return cls(*_connect(timeout, max_read_retries, False))

    @property
    def client_id(self) -> str:
        return self._session.client_id

    @property
    def base_url(self) -> str:
        return self.app.api._root

    def __enter__(self) -> Self:
        self.app.__enter__()
        return self

    def close(self) -> None:
        """停止动态和计时、释放连接及会话。"""
        self._session.forget()
        self.app.__exit__()

    def __exit__(self, *args: object) -> None:
        self.close()


class AsyncHolaPlatform:
    """异步连接本机已登录的 Hola Chat。"""

    def __init__(self, app: AsyncHolaApp, pipe: _Pipe, session: _Session):
        self.app = app
        self.user = _AsyncUser(app, session)
        self.activity = _AsyncActivity(_Activity(pipe))
        self.stats = _AsyncStats(_Stats(pipe))
        self.share = _AsyncShare(_Share(pipe))
        self.friends = _AsyncFriends(_Friends(app.api._client, pipe, self.user.id))
        self.store = _AsyncStore(_Store(pipe))
        self.dlc = _AsyncDlc(_Dlc(pipe))
        self.cloud = _AsyncCloud(_Cloud(app.api._client))
        self.shared = _AsyncShared(_Shared(app.api._client))
        self.achievements = _AsyncAchievements(_Achievements(app.api._client))
        self.leaderboards = _AsyncLeaderboards(_Leaderboards(app.api._client))
        self._session = session

    @classmethod
    async def connect(cls, *, timeout: float | None = 60, max_read_retries: int = 0) -> Self:
        """异步连接启动应用的 Windows 版 Hola Chat。"""
        return cls(*await _run(_connect, timeout, max_read_retries, True))

    @property
    def client_id(self) -> str:
        return self._session.client_id

    @property
    def base_url(self) -> str:
        return self.app.api._client._root

    async def __aenter__(self) -> Self:
        await self.app.__aenter__()
        return self

    async def aclose(self) -> None:
        """停止动态和计时、释放连接及会话。"""
        try:
            # Stop new requests synchronously. If a pipe operation is in flight,
            # queue the blocking part before yielding and keep it on cancellation.
            if not self._session.forget(wait=False):
                cleanup = asyncio.get_running_loop().run_in_executor(None, self._session.forget)
                await asyncio.shield(cleanup)
        finally:
            await self.app.__aexit__()

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()
