"""Windows desktop application sessions. The pipe never carries OAuth bearer credentials."""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
import json
import os
import secrets
from threading import Event, Lock
import time
from typing import Self
import unicodedata

from ._oauth import _Credentials, _OAuth, _Session, _proof, _scope, _secret, _valid_id
from ._platform_data import (
    _Achievements, _AsyncAchievements, _AsyncCloud, _AsyncLeaderboards, _Cloud, _Leaderboards,
)
from ._platform_store import _AsyncStore, _Store, _STORE_ERRORS
from ._transport import HolaOAuthError, _json_object, _remaining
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


def _invalid() -> HolaOAuthError:
    return HolaOAuthError("invalid_response", "桌面授权响应无效")


def _disconnected() -> HolaOAuthError:
    return HolaOAuthError("desktop_disconnected", "与 Hola Chat 的连接已断开")


def _unknown_share() -> HolaOAuthError:
    return HolaOAuthError("share_outcome_unknown", "无法确认分享结果，消息可能已送达。请先核对聊天记录，不要自动重发。")


def _name() -> str:
    import ctypes as c
    session = c.c_uint32()
    if not c.windll.kernel32.ProcessIdToSessionId(os.getpid(), c.byref(session)):
        raise OSError
    return rf"\\.\pipe\Hola.Apps.1.{session.value}"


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
            raise HolaOAuthError("unsupported_platform", "应用中心连接需要 Windows")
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
            raise HolaOAuthError("desktop_unavailable", "请先打开并登录当前 Windows 用户的 Hola Chat") from None

    def _release(self) -> None:
        if self._handle is not None:
            import _winapi as win
            handle, self._handle = self._handle, None
            win.CloseHandle(handle)

    def close(self) -> None:
        self._stop.set()
        with self._lock:
            self._release()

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
                    raise HolaOAuthError("timeout", "等待聊天客户端超时，请核对授权结果")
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
        body = json.dumps({"v": 1, "type": kind, **fields}, ensure_ascii=False).encode("utf-8")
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
        except (OSError, HolaOAuthError) as error:
            if isinstance(error, HolaOAuthError) and error.code in {"store_conflict", "store_unavailable"}:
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
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=_json_object)
    except (ValueError, RecursionError):
        raise _invalid() from None
    if not isinstance(result, dict) or type(result.get("v")) is not int or result["v"] != 1:
        raise _invalid()
    if "error" in result:
        error = result["error"]
        if len(result) == 2 and kind == "share" and error == "share_outcome_unknown":
            raise _unknown_share()
        if len(result) == 2 and kind.startswith("store_") and isinstance(error, str) and error in _STORE_ERRORS:
            raise HolaOAuthError(error, _STORE_ERRORS[error])
        if len(result) != 2 or not isinstance(error, str) or error not in _ERRORS:
            raise _invalid()
        raise HolaOAuthError(error, _ERRORS[error])
    if kind == "connect":
        revision = result.get("revision")
        if (len(result) != 4 or not _secret(result.get("code"), "hac_") or
                not isinstance(result.get("state"), str) or not result["state"].isascii() or
                not _valid_id(revision)):
            raise _invalid()
    elif kind == "share":
        if len(result) != 2 or type(result.get("shared")) is not bool:
            raise _invalid()
    elif kind.startswith("store_"):
        # Store-specific validation also matches the requested quote or order.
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


class _User:
    def __init__(self, app: HolaApp):
        self._app = app

    def get(self) -> HolaIdentity:
        """读取当前账号标识和名称。"""
        return self._app.me()


class _AsyncUser:
    def __init__(self, app: AsyncHolaApp):
        self._app = app

    async def get(self) -> HolaIdentity:
        """读取当前账号标识和名称。"""
        return await self._app.me()


def _connect(auth: _OAuth, scopes: Sequence[str]) -> tuple[_Pipe, _Session, _Credentials]:
    if auth._site[3] or not auth._client_id.startswith("app-") or not _valid_id(auth._client_id[4:]):
        raise ValueError("请提供站点根地址和第三方应用编号")
    scope = _scope(scopes)
    _remaining()
    pipe = _Pipe()
    try:
        state, verifier, challenge = _proof()
        response = pipe.request("connect", timeout=_CONSENT_SECONDS, site=auth._issuer, clientId=auth._client_id, scope=scope,
                                state=state, codeChallenge=challenge)
        if not secrets.compare_digest(response["state"], state):
            raise _invalid()
        credentials = auth._exchange(scope, grant_type="authorization_code", code=response["code"],
                                     redirect_uri="com.hola.apps:/oauth/callback", code_verifier=verifier)
        if credentials.revision != response["revision"]:
            raise _invalid()
        pipe.request("activity", timeout=_ACTIVATION_SECONDS, active=True, detail="")
        session = _Session(auth, scope, credentials)
        session.close_desktop = pipe.close
        return pipe, session, credentials
    except BaseException:
        pipe.close()
        raise


class HolaPlatform:
    """连接本机已登录的 Hola Chat，获得应用授权、动态和游玩统计。"""

    def __init__(self, app: HolaApp, pipe: _Pipe, session: _Session):
        self.app = app
        self.user = _User(app)
        self.activity = _Activity(pipe)
        self.stats = _Stats(pipe)
        self.share = _Share(pipe)
        self.store = _Store(pipe)
        self.cloud = _Cloud(app.api)
        self.achievements = _Achievements(app.api)
        self.leaderboards = _Leaderboards(app.api)
        self._pipe, self._session = pipe, session

    @classmethod
    def connect(cls, base_url: str, client_id: str, *, scopes: Sequence[str] = ("profile",),
                timeout: float | None = 60, max_read_retries: int = 0) -> Self:
        """在 Windows 上等待用户确认，成功后开始计时。timeout 限制单次 HTTP 请求。"""
        auth = _OAuth(base_url, client_id, timeout=timeout, max_read_retries=max_read_retries)
        pipe, session, grant = _connect(auth, scopes)
        app = HolaApp(base_url, grant.access, timeout=timeout, max_read_retries=max_read_retries)
        app.api._oauth, app.api._token = session, ""
        return cls(app, pipe, session)

    def revoke(self) -> None:
        """结束计时并撤销当前应用授权。"""
        self.app.revoke()

    def __enter__(self) -> Self:
        self.app.__enter__()
        return self

    def close(self) -> None:
        """停止动态和计时、释放连接。授权保留。"""
        self._pipe.close()
        self._session.forget()
        self.app.__exit__()

    def __exit__(self, *args: object) -> None:
        self.close()


class AsyncHolaPlatform:
    """异步连接本机已登录的 Hola Chat。"""

    def __init__(self, app: AsyncHolaApp, pipe: _Pipe, session: _Session):
        self.app = app
        self.user = _AsyncUser(app)
        self.activity = _AsyncActivity(_Activity(pipe))
        self.stats = _AsyncStats(_Stats(pipe))
        self.share = _AsyncShare(_Share(pipe))
        self.store = _AsyncStore(_Store(pipe))
        self.cloud = _AsyncCloud(_Cloud(app.api._client))
        self.achievements = _AsyncAchievements(_Achievements(app.api._client))
        self.leaderboards = _AsyncLeaderboards(_Leaderboards(app.api._client))
        self._pipe, self._session = pipe, session

    @classmethod
    async def connect(cls, base_url: str, client_id: str, *, scopes: Sequence[str] = ("profile",),
                      timeout: float | None = 60, max_read_retries: int = 0) -> Self:
        """异步等待桌面授权与凭据兑换，成功后开始计时。"""
        auth = _OAuth(base_url, client_id, timeout=timeout, max_read_retries=max_read_retries)
        pipe, session, grant = await _run(_connect, auth, scopes)
        app = AsyncHolaApp(base_url, grant.access, timeout=timeout, max_read_retries=max_read_retries)
        app.api._client._oauth, app.api._client._token = session, ""
        return cls(app, pipe, session)

    async def revoke(self) -> None:
        """结束计时并撤销当前应用授权。"""
        await self.app.revoke()

    async def __aenter__(self) -> Self:
        await self.app.__aenter__()
        return self

    async def aclose(self) -> None:
        """停止动态和计时、释放连接。授权保留。"""
        await _run(self._pipe.close)
        await _run(self._session.forget)
        await self.app.__aexit__()

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()
