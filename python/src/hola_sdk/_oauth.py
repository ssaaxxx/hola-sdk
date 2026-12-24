"""OAuth authorization for installed applications. Credentials live in one app instance."""

from __future__ import annotations

from base64 import urlsafe_b64encode
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from contextvars import copy_context
from dataclasses import dataclass
from hashlib import sha256
import http.client
import json
import math
import re
import secrets
import socket
from threading import Condition, Event, Lock, Thread
import time
from urllib.parse import parse_qsl, urlencode
import webbrowser

from ._transport import HolaOAuthError, _connection, _json_object, _remaining, _site, _validate_options
from ._workflows import _run
from .app import AsyncHolaApp, HolaApp

_CALLBACK = "/oauth/callback"
_MAX_RESPONSE = 16 * 1024
_SCOPES = ("profile", "wallet.read", "cloud.save", "achievements", "leaderboards")
_KEY = re.compile(r"[a-z][a-z0-9_-]{0,47}")
_Browser = Callable[[str], object]


def _scope(scopes: Sequence[str]) -> str:
    if (isinstance(scopes, str) or not isinstance(scopes, Sequence)
            or any(s not in _SCOPES for s in scopes) or "profile" not in scopes
            or len(set(scopes)) != len(scopes)):
        raise ValueError("scopes 必须包含 profile，不能包含未知或重复权限")
    return " ".join(s for s in _SCOPES if s in scopes)


def _valid_id(value: object) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{32}", value)) and value != "0" * 32


def _required_scope(method: str, path: str) -> str | None:
    if method == "GET":
        if path == "/oauth/me":
            return "profile"
        if path == "/api/fruit/balance":
            return "wallet.read"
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


def _proof() -> tuple[str, str, str]:
    state, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    challenge = urlsafe_b64encode(sha256(verifier.encode("ascii")).digest()).rstrip(b"=").decode()
    return state, verifier, challenge


def _secret(value: object, prefix: str) -> bool:
    return isinstance(value, str) and value.startswith(prefix) and re.fullmatch(r"[A-Za-z0-9_-]{5,2048}", value) is not None


def _limited(seconds: int) -> HolaOAuthError:
    return HolaOAuthError("rate_limited", f"站点限流，本次请求未受理，请在 {seconds} 秒后重试", retry_after=seconds)


def _parse_callback(raw: bytes, host: str, issuer: str, state: str) -> str | None:
    # Accept exactly one complete origin-form request. No access log or reflected fields.
    try:
        lines = raw.decode("ascii").split("\r\n")
        method, target, protocol = lines[0].split(" ")
        path, _, query = target.partition("?")
        if (method != "GET" or protocol != "HTTP/1.1" or path != _CALLBACK or "#" in target
                or lines[-2:] != ["", ""]):
            return None
        hosts = [line[5:].strip() for line in lines[1:] if line.lower().startswith("host:")]
        if hosts != [host]:
            return None
        fields = dict(parse_qsl(query, keep_blank_values=True, strict_parsing=True, max_num_fields=3))
    except ValueError:
        return None
    if len(fields) != 3 or fields.get("iss") != issuer or fields.get("state") != state:
        return None
    if fields.get("error") == "access_denied":
        return ""
    code = fields.get("code")
    return code if _secret(code, "hac_") else None


def _browser_error() -> HolaOAuthError:
    return HolaOAuthError("browser_error", "无法打开浏览器，请检查默认浏览器设置")


def _receive(listener: socket.socket, host: str, issuer: str, state: str, deadline: float, stop: Event) -> str:
    while not stop.is_set() and (remaining := deadline - time.monotonic()) > 0:
        _remaining()
        listener.settimeout(min(remaining, 0.1))
        try:
            client, _ = listener.accept()
        except TimeoutError:
            continue
        with client:
            data = bytearray()
            read_by = min(deadline, time.monotonic() + 2)
            try:
                while b"\r\n\r\n" not in data and len(data) < _MAX_RESPONSE and not stop.is_set():
                    _remaining()
                    if (left := read_by - time.monotonic()) <= 0:
                        break
                    client.settimeout(min(left, 0.1))
                    try:
                        chunk = client.recv(_MAX_RESPONSE - len(data))
                    except TimeoutError:
                        continue
                    if not chunk:
                        break
                    data.extend(chunk)
            except OSError:
                continue
            code = _parse_callback(bytes(data), host, issuer, state)
            status = b"400 Bad Request" if code is None else b"200 OK"
            text = "无效的授权回调。" if code is None else "已取消授权。" if not code else "请返回应用确认授权结果。"
            body = ("Hola\n\n" + text + "可以关闭此页面。").encode()
            try:
                client.sendall(b"HTTP/1.1 " + status + b"\r\nConnection: close\r\nCache-Control: no-store\r\n"
                               b"Referrer-Policy: no-referrer\r\nContent-Security-Policy: default-src 'none'\r\n"
                               b"Content-Type: text/plain; charset=utf-8\r\nContent-Length: "
                               + str(len(body)).encode() + b"\r\n\r\n" + body)
            except OSError:
                pass
        if code is not None:
            return code
    if stop.is_set():
        raise _browser_error()
    raise HolaOAuthError("timeout", "等待浏览器授权超时，请重新登录")


@dataclass(frozen=True, repr=False, slots=True)
class _Credentials:
    user_id: str
    revision: str
    access: str
    refresh: str
    renew_at: float


class _Session:
    def __init__(self, auth: _OAuth, scope: str, credentials: _Credentials):
        self._auth = auth
        self._scope = scope
        self._credentials: _Credentials | None = credentials
        self._revoke_only: str | None = None
        self._lock = Lock()
        self._idle = Condition()
        self._readers = 0
        self._retry_at = 0.0
        self.user_id = credentials.user_id
        self.close_desktop: Callable[[], None] | None = None

    def forget(self) -> None:
        with self._lock:
            self._credentials = self._revoke_only = None

    def check_route(self, method: str, path: str) -> None:
        if _required_scope(method, path) not in self._scope.split():
            raise HolaOAuthError("insufficient_scope", "当前应用授权不允许此操作")

    @contextmanager
    def _exclusive(self) -> Iterator[None]:
        # Serialize credential changes, not the resource requests themselves.
        while not self._lock.acquire(timeout=0.1):
            _remaining()
        try:
            _remaining()
            yield
        finally:
            self._lock.release()

    def _current(self) -> _Credentials:
        if self._credentials is None:
            raise HolaOAuthError("login_required", "当前授权已结束或续期未确认，请重新登录")
        return self._credentials

    def _check_cooldown(self) -> None:
        delay = self._retry_at - time.monotonic()
        if delay > 0:
            raise _limited(math.ceil(delay))

    @contextmanager
    def access(self) -> Iterator[str]:
        with self._exclusive():
            current = self._current()
            self._check_cooldown()
            if current.renew_at <= time.monotonic():
                # No new reads can start here. Existing reads finish without taking _lock.
                with self._idle:
                    while self._readers:
                        self._idle.wait(0.1)
                        _remaining()
                # If the response is lost, a second exchange could revoke a successful rotation.
                self._credentials = None
                try:
                    new = self._auth._exchange(self._scope, grant_type="refresh_token", refresh_token=current.refresh)
                except HolaOAuthError as error:
                    # Only an explicit refusal before exchange leaves the refresh token unspent.
                    if error.code == "rate_limited" and error.retry_after is not None:
                        self._credentials = current
                        self._retry_at = time.monotonic() + error.retry_after
                    raise
                if (new.user_id != self.user_id or new.revision != current.revision or
                        new.refresh == current.refresh or new.access == current.access):
                    raise HolaOAuthError("invalid_response", "续期结果与原授权不符，请重新登录")
                self._credentials = current = new
            with self._idle:
                self._readers += 1
        try:
            yield current.access
        finally:
            with self._idle:
                self._readers -= 1
                if not self._readers:
                    self._idle.notify_all()

    def revoke(self) -> None:
        if self.close_desktop:
            self.close_desktop()
        with self._exclusive():
            if self._revoke_only is not None:
                self._check_cooldown()
                token = self._revoke_only
            else:
                token = self._current().refresh
            self._credentials = None
            self._revoke_only = None
            try:
                self._auth._post("/oauth/revoke", token=token)
            except HolaOAuthError as error:
                if error.code == "rate_limited" and error.retry_after is not None:
                    self._revoke_only = token
                    self._retry_at = time.monotonic() + error.retry_after
                raise


class _OAuth:
    def __init__(self, base_url: str, client_id: str, *, timeout: float | None = 60, max_read_retries: int = 0):
        """传入站点地址和已获批的公开应用编号。无需密码或应用密钥。"""
        self._site = _site(base_url)
        _validate_options(timeout, max_read_retries)
        if not isinstance(client_id, str) or not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", client_id):
            raise ValueError("client_id 格式不正确")
        scheme, host, port, _ = self._site
        authority = f"[{host}]" if ":" in host else host
        if port and port != (443 if scheme == "https" else 80):
            authority += f":{port}"
        self._issuer = f"{scheme}://{authority}"
        self._base_url = base_url
        self._client_id = client_id
        self._timeout = timeout
        self._max_read_retries = max_read_retries
        self._opener_lock = Lock()
        self._unfinished: set[Event] = set()

    def _post(self, path: str, **fields: str) -> dict:
        _remaining()
        scheme, host, port, prefix = self._site
        # No Bearer token, cookies, redirects or retries on these form endpoints.
        connection = _connection(scheme, host, port, self._timeout)
        try:
            connection.request("POST", prefix + path, urlencode(dict(client_id=self._client_id, **fields)),
                               {"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"})
            with connection.getresponse() as response:
                expected = response.length
                data = response.read(_MAX_RESPONSE + 1)
                if path == "/oauth/revoke" and response.status == 200:
                    if data or expected:
                        raise HolaOAuthError("unconfirmed", "未能确认撤销结果，请在账号设置中核对授权")
                    return {}
                if len(data) > _MAX_RESPONSE or expected is not None and len(data) != expected:
                    raise ValueError
                if response.headers.get_content_type() != "application/json":
                    raise ValueError
                result = json.loads(data, object_pairs_hook=_json_object)
                if not isinstance(result, dict):
                    raise ValueError
                if response.status == 200:
                    return result
                if (response.status == 429 and result.get("code") == "rate_limited"
                        and result.get("submitted", False) is False):
                    value = (response.getheader("Retry-After") or "").strip()
                    seconds = int(value) if re.fullmatch(r"[0-9]{1,10}", value) else 0
                    raise _limited(seconds if 0 < seconds <= 2 ** 31 - 1 else 1)
                code = result.get("error")
                if code in ("invalid_client", "invalid_scope", "invalid_grant", "invalid_request",
                            "unauthorized_client", "unsupported_grant_type"):
                    raise HolaOAuthError(code, f"应用授权请求被拒绝（{code}），请核对应用后重新登录")
        except (ValueError, RecursionError):
            raise HolaOAuthError("invalid_response", "无效的授权响应，请重新登录") from None
        except (OSError, http.client.HTTPException):
            pass
        finally:
            connection.close()
        raise HolaOAuthError("unconfirmed", "未能确认授权请求结果，请在账号设置中核对授权，勿重放凭据")

    def _exchange(self, scope: str, **fields: str) -> _Credentials:
        started = time.monotonic()
        result = self._post("/oauth/token", **fields)
        access, refresh = result.get("access_token"), result.get("refresh_token")
        ttl, user, revision = result.get("expires_in"), result.get("user_id"), result.get("revision")
        if (result.get("token_type") != "Bearer" or result.get("scope") != scope or
                not _secret(access, "haa_") or not _secret(refresh, "har_") or
                not isinstance(user, str) or not user.strip() or not _valid_id(revision) or
                type(ttl) is not int or not 0 < ttl <= 1800):
            raise HolaOAuthError("invalid_response", "授权响应不完整或范围不符，请重新登录")
        return _Credentials(user, revision, access, refresh, started + ttl - min(60, ttl / 10))

    def _login(self, scopes: Sequence[str], open_browser: _Browser | None, timeout: float) -> tuple[_Session, str]:
        scope = _scope(scopes)
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError("等待授权的 timeout 必须为正数")
        _remaining()
        state, verifier, challenge = _proof()
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
            if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                listener.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            listener.bind(("127.0.0.1", 0))
            listener.listen(4)
            host = f"127.0.0.1:{listener.getsockname()[1]}"
            redirect = f"http://{host}{_CALLBACK}"
            url = self._issuer + self._site[3] + "/oauth/authorize?" + urlencode({
                "client_id": self._client_id, "response_type": "code", "scope": scope,
                "state": state, "redirect_uri": redirect, "code_challenge": challenge,
                "code_challenge_method": "S256",
            })
            code = self._authorize(listener, host, state, url, open_browser or webbrowser.open, timeout)
        credentials = self._exchange(scope, grant_type="authorization_code", code=code, redirect_uri=redirect,
                                     code_verifier=verifier)
        return _Session(self, scope, credentials), credentials.access

    def _authorize(self, listener: socket.socket, host: str, state: str, url: str,
                   opener: _Browser, timeout: float) -> str:
        # Only the login thread owns the listener and exchanges a code. A user-supplied
        # opener may wait for the callback or block beyond the login deadline.
        deadline = time.monotonic() + timeout
        done, failed = Event(), Event()
        with self._opener_lock:
            if self._unfinished:
                raise HolaOAuthError("browser_error", "上一次打开浏览器的操作还未结束，请稍后重试")

        def launch() -> None:
            try:
                _remaining()
                if time.monotonic() < deadline and opener(url) is False:
                    failed.set()
            except Exception:
                failed.set()
            finally:
                with self._opener_lock:
                    done.set()
                    self._unfinished.discard(done)

        Thread(target=copy_context().run, args=(launch,), daemon=True).start()
        try:
            code = _receive(listener, host, self._issuer, state, deadline, failed)
            while True:
                _remaining()
                left = deadline - time.monotonic()
                if left <= 0:
                    raise HolaOAuthError("timeout", "等待浏览器授权超时，请重新登录")
                if done.is_set():
                    break
                done.wait(min(left, 0.1))
            if failed.is_set():
                raise _browser_error()
            if not code:
                raise HolaOAuthError("access_denied", "用户已取消授权")
            return code
        finally:
            # Python cannot terminate a blocked external function. Do not accumulate
            # more stuck threads on repeated login attempts with the same instance.
            with self._opener_lock:
                if not done.is_set():
                    self._unfinished.add(done)


class HolaOAuth(_OAuth):
    """使用系统浏览器授权，返回同步应用。"""

    def login(self, *, scopes: Sequence[str] = ("profile",), open_browser: _Browser | None = None,
              timeout: float = 180) -> HolaApp:
        """打开授权页并等待本机回调。同步 open_browser 在工作线程接收网址，返回 False 表示启动失败。"""
        session, access = self._login(scopes, open_browser, timeout)
        app = HolaApp(self._base_url, access, timeout=self._timeout, max_read_retries=self._max_read_retries)
        app.api._oauth, app.api._token = session, ""
        return app


class AsyncHolaOAuth(_OAuth):
    """使用系统浏览器授权，返回异步应用。"""

    async def login(self, *, scopes: Sequence[str] = ("profile",), open_browser: _Browser | None = None,
                    timeout: float = 180) -> AsyncHolaApp:
        """异步等待授权。可选的同步 open_browser 回调在工作线程中执行。"""
        session, access = await _run(self._login, scopes, open_browser, timeout)
        app = AsyncHolaApp(self._base_url, access, timeout=self._timeout, max_read_retries=self._max_read_retries)
        app.api._client._oauth, app.api._client._token = session, ""
        return app
