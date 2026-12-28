"""HTTP transport shared by synchronous and asynchronous resources."""

from __future__ import annotations

from decimal import Decimal
import gzip
import io
import http.client
import ipaddress
import json
import math
import re
import select
import socket
import threading
import time
import zlib
from contextlib import nullcontext
from contextvars import ContextVar
from email.utils import parsedate_to_datetime
from urllib.parse import quote, unquote, urlencode, urlsplit
from typing import Any, Self, TYPE_CHECKING

if TYPE_CHECKING:
    from ._session import _Session
    from ._streams import _Transfer


_MAX_RESPONSE_BYTES = 32 * 1024 * 1024
_MAX_ERROR_BYTES = 64 * 1024
_READ_RETRY_STATUSES = {429, 502, 503, 504}
_MAX_RETRY_DELAY = 30
_cancel: ContextVar[threading.Event | None] = ContextVar("hola_cancel", default=None)
_deadline: ContextVar[float | None] = ContextVar("hola_deadline", default=None)


class HolaError(Exception):
    """一次 API 请求失败。读取业务结果时仍需核对成功响应中的状态。"""

    operation_id: str | None = None
    upload_operation_id: str | None = None
    media_id: str | None = None


class HolaCancelledError(HolaError):
    """调用方停止了传输。需核对原操作是否已经生效。"""

    category = "cancelled"


class HolaPlatformError(HolaError):
    """应用连接、续期或桌面操作失败。code 为本地错误或站点返回的标准错误。"""

    def __init__(self, code: str, message: str, *, retry_after: int | None = None):
        self.code = code
        self.retry_after = retry_after
        self.category = {"access_denied": "cancelled", "insufficient_scope": "permission",
                         "rate_limited": "rate_limit", "invalid_response": "invalid_response",
                         "share_outcome_unknown": "unconfirmed", "store_outcome_unknown": "unconfirmed",
                         "store_conflict": "conflict", "store_unavailable": "unavailable"}.get(code, "authentication")
        super().__init__(message)


def _json_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("授权响应包含重复字段")
    return obj


def _remaining() -> float | None:
    if (event := _cancel.get()) is not None and event.is_set():
        raise HolaCancelledError("已取消等待，请先核对原操作结果")
    deadline = _deadline.get()
    if deadline is None:
        return None
    seconds = deadline - time.monotonic()
    if seconds <= 0:
        raise TimeoutError("等待支付超时，请按原订单号继续核对状态")
    return seconds


def _pause(seconds: float) -> None:
    if (remaining := _remaining()) is not None:
        seconds = min(seconds, remaining)
    if (event := _cancel.get()) is not None:
        event.wait(seconds)
    else:
        time.sleep(seconds)
    _remaining()


class HolaApiError(HolaError):
    """HTTP 非成功响应。submitted 只描述本次尝试，retry_after 保留服务器响应头原值。"""

    def __init__(self, status_code: int, *, code: str | None, message: str,
                 request_id: str | None, error_field: str | None, retry_after: str | None,
                 submitted: bool | None = None):
        self.status_code = status_code
        self.code = code
        self.message = message
        self.request_id = request_id
        self.error_field = error_field
        self.retry_after = retry_after
        self.submitted = submitted
        self.category = {401: "authentication", 403: "permission", 429: "rate_limit"}.get(
            status_code, "server" if 500 <= status_code < 600 else "request")
        super().__init__(f"HTTP {status_code} {code or ''} {message}")


class HolaTransportError(HolaError):
    """网络错误或响应格式异常。写操作可能已经生效。"""

    def __init__(self, message: str, *, request_id: str | None = None, category: str = "invalid_response"):
        self.request_id = request_id
        self.category = category
        super().__init__(message)


def _retry_delay(error: HolaApiError | HolaTransportError, attempt: int) -> float | None:
    delay: float = 0.25 * 2 ** attempt
    if isinstance(error, HolaTransportError):
        return delay if error.category == "network" else None
    if error.status_code not in _READ_RETRY_STATUSES:
        return None
    if error.retry_after is None:
        return delay
    value = error.retry_after.strip()
    try:
        if value.isascii() and value.isdecimal():
            delay = int(value)
        else:
            delay = max(0.0, parsedate_to_datetime(value).timestamp() - time.time())
    except (ValueError, TypeError, OverflowError, OSError):
        return None
    return delay if delay <= _MAX_RETRY_DELAY else None


def _site(base_url: str) -> tuple[str, str, int | None, str]:
    if not isinstance(base_url, str) or not base_url or re.search(r"[\s\x00-\x1f\x7f\\?#]", base_url):
        raise ValueError("base_url 必须是完整站点地址，不能携带查询或片段")
    try:
        url = urlsplit(base_url)
        host = url.hostname
        port = url.port
    except ValueError:
        raise ValueError("base_url 格式不正确") from None
    if not host or url.username is not None or "%" in url.netloc or port == 0 or url.netloc.endswith(":"):
        raise ValueError("base_url 需要有效的站点主机和端口，不能携带登录信息")
    try:
        address = ipaddress.ip_address(host)
        local = address.is_loopback
        host = str(address)
    except ValueError:
        local = host == "localhost"
        host = host.encode("idna").decode("ascii")
        if not re.fullmatch(r"[a-zA-Z0-9_.-]+", host) or "[" in url.netloc:
            raise ValueError("base_url 主机名无效")
    if url.scheme != "https" and not (url.scheme == "http" and local):
        raise ValueError("base_url 必须使用 HTTPS，仅本机调试允许 HTTP")
    path = unquote(url.path)
    if (re.search(r"[\x00-\x1f\x7f\\]", path) or re.search(r"%(?![a-fA-F0-9]{2})", url.path)
            or any(part in (".", "..") for part in path.split("/"))):
        raise ValueError("base_url 中的站点路径无效")
    return url.scheme, host, port, quote(url.path.rstrip("/"), safe="/%")


def _segment(value: str) -> str:
    if not isinstance(value, str) or not value or value in (".", "..") or re.search(r"[\x00-\x1f\x7f/\\]", value):
        raise ValueError("需要非空的单个路径参数")
    return quote(value, safe="")


def _query(values: dict[str, object]) -> str:
    return urlencode({name: str(value).lower() if isinstance(value, bool) else value
                      for name, value in values.items() if value is not None})


def _connection(scheme: str, host: str, port: int | None, timeout: float | None) -> http.client.HTTPConnection:
    connect = http.client.HTTPSConnection if scheme == "https" else http.client.HTTPConnection
    # An unbracketed IPv6 host with no explicit port is parsed again as host:port.
    connection = connect(host, port or connect.default_port, timeout=timeout)
    connection.set_debuglevel(0)
    return connection


def _validate_options(timeout: float | None, max_read_retries: int) -> None:
    if timeout is not None and (not math.isfinite(timeout) or timeout <= 0):
        raise ValueError("timeout 必须是正数或 None")
    if type(max_read_retries) is not int or not 0 <= max_read_retries <= 3:
        raise ValueError("max_read_retries 必须为 0 至 3 之间的整数")


class _Transport:
    def __init__(self, base_url: str, token: str, *, timeout: float | None = 60, max_read_retries: int = 0):
        """timeout 限制单次阻塞操作。max_read_retries 允许普通 GET 额外重试 0 到 3 次。"""
        self._scheme, self._host, self._port, self._prefix = _site(base_url)
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
            raise ValueError("请传入个人 API 令牌原文，省略 Bearer 前缀")
        _validate_options(timeout, max_read_retries)
        self._token = token
        self._session: _Session | None = None
        self._timeout = timeout
        self._max_read_retries = max_read_retries
        self._root = base_url.rstrip("/")
        self._lock = threading.Lock()
        self._reuse = False
        self._idle: list[http.client.HTTPConnection] = []

    def __enter__(self) -> Self:
        """仅在 with 作用域内保留空闲连接，原有普通调用仍逐次关闭。"""
        with self._lock:
            if self._reuse:
                raise RuntimeError("客户端已在上下文中")
            self._reuse = True
        return self

    def __exit__(self, *args: object) -> None:
        with self._lock:
            self._reuse = False
            idle, self._idle = self._idle, []
        for connection in idle:
            connection.close()

    def _connect(self) -> http.client.HTTPConnection:
        while True:
            timeout = self._timeout
            if (remaining := _remaining()) is not None:
                timeout = min(timeout, remaining) if timeout is not None else remaining
            with self._lock:
                if not self._idle:
                    break
                idle = self._idle.pop()
            # Reconnect before writing to a closed idle socket. Each checkout
            # must apply its own deadline, even following a timed payment wait.
            try:
                if idle.sock is not None and not select.select([idle.sock], [], [], 0)[0]:
                    if idle.timeout != timeout:
                        idle.sock.settimeout(timeout)
                        idle.timeout = timeout
                    return idle
            except (OSError, ValueError):
                pass
            idle.close()
        return _connection(self._scheme, self._host, self._port, timeout)

    def _release(self, connection: http.client.HTTPConnection, reusable: bool) -> None:
        # Limit only idle connections. A slow stream never blocks other requests.
        if reusable and connection.sock is not None:
            with self._lock:
                if self._reuse and len(self._idle) < 4:
                    self._idle.append(connection)
                    return
        connection.close()

    @staticmethod
    def _redact(text: str | None, token: str) -> str | None:
        return text.replace(token, "***") if text else None

    def _api_error(self, response: http.client.HTTPResponse, data: bytes, token: str) -> HolaApiError:
        try:
            payload = json.loads(data, object_pairs_hook=_json_object if self._session else None)
        except (ValueError, RecursionError):
            payload = None

        def field(name: str, fallback: str | None = None) -> str | None:
            text = payload.get(name) if isinstance(payload, dict) else None
            if not isinstance(text, str) or not text:
                text = fallback
            return self._redact(text, token)

        submitted = payload.get("submitted") if isinstance(payload, dict) else None
        return HolaApiError(
            response.status, code=field("code"), message=field("message") or "请求未成功",
            request_id=field("requestId", response.getheader("X-Request-Id")),
            error_field=field("errorField"),
            retry_after=(self._redact(response.getheader("Retry-After"), token) or "")
            if "Retry-After" in response.headers else None,
            submitted=submitted if isinstance(submitted, bool) else None,
        )

    def _request(self, method: str, path: str, *, query: dict[str, object] | None = None,
                 body: object = None, content_type: str | None = None,
                 accept: str = "application/json", statuses: tuple[int, ...] = (200,),
                 array: bool = False, transfer: _Transfer | None = None) -> Any:
        if self._session:
            self._session.check_route(method, path)
        target = self._prefix + path
        if query and (encoded := _query(query)):
            target += "?" + encoded
        headers = {"Accept": accept}
        shared = self._session is not None and path.startswith("/api/platform/shared/")
        if shared:
            headers["Accept-Encoding"] = "gzip"
        data: Any = None
        if content_type is not None:
            headers["Content-Type"] = content_type
            if transfer is not None:
                transfer.check()
                if (length := transfer.remaining_bytes()) is not None:
                    headers["Content-Length"] = str(length)
                data = transfer.chunks(length)
            elif content_type == "application/json":
                if not isinstance(body, dict):
                    raise TypeError("JSON 请求正文必须是字典")
                if path == "/api/fruit/collections/orders":
                    from ._helpers import _is_price
                    amount = body.get("amount")
                    if not isinstance(amount, str) and not _is_price(amount):
                        raise ValueError("收款金额应为 0.01 至 1000000 果果，请使用整数或 Decimal")
                    if isinstance(amount, Decimal):
                        body = {**body, "amount": format(amount, "f")}
                data = json.dumps(body, ensure_ascii=False, allow_nan=False, separators=(",", ":") if shared else None).encode("utf-8")
            elif isinstance(body, bytes):
                data = body
            else:
                raise TypeError("二进制请求正文必须为 bytes")

        # Never replay writes or append a second response to a partially written stream.
        retries = self._max_read_retries if method == "GET" and transfer is None else 0
        for attempt in range(retries + 1):
            if transfer is not None:
                transfer.check()
            # Acquire the token for this attempt, including a fresh check before retrying a GET.
            with self._session.access() if self._session else nullcontext(self._token) as token:
                headers["Authorization"] = "Bearer " + token
                try:
                    return self._exchange(method, target, data, headers, statuses, accept, array, transfer)
                except (HolaApiError, HolaTransportError) as error:
                    if attempt == retries or (delay := _retry_delay(error, attempt)) is None:
                        raise
            _pause(delay)

    def _exchange(self, method: str, target: str, data: Any, headers: dict[str, str],
                  statuses: tuple[int, ...], accept: str, array: bool, transfer: _Transfer | None) -> Any:
        connection = self._connect()
        token = headers["Authorization"][7:]
        reusable = False
        request_id = None
        try:
            connection.request(method, target, body=data, headers=headers)
            with connection.getresponse() as response:
                request_id = self._redact(response.getheader("X-Request-Id"), token)
                if not 200 <= response.status < 300:
                    # The status and Retry-After still govern if an error body is interrupted.
                    try:
                        length = response.length
                        detail = response.read(_MAX_ERROR_BYTES + 1 if self._session else _MAX_ERROR_BYTES)
                        # A partial error must never confirm that a cloud slot is empty.
                        if self._session and (len(detail) > _MAX_ERROR_BYTES or
                                              (length is not None and len(detail) != length)):
                            detail = b""
                    except (OSError, http.client.HTTPException):
                        detail = b""
                    raise self._api_error(response, detail, token)
                if response.status not in statuses:
                    raise HolaTransportError("成功响应的状态不符合 API 契约", request_id=request_id)
                if response.status == 204:
                    response.read()
                    reusable = not response.will_close
                    return None
                if response.headers.get_content_type() != accept:
                    raise HolaTransportError("成功响应的内容类型不符合 API 契约", request_id=request_id)
                length = response.length
                if transfer is not None and method == "GET":
                    size = transfer.copy_from(response, request_id, _MAX_RESPONSE_BYTES)
                    reusable = not response.will_close
                    return size
                result = response.read(_MAX_RESPONSE_BYTES + 1)
                if len(result) > _MAX_RESPONSE_BYTES or (length is not None and length != len(result)):
                    raise HolaTransportError("响应超过 32 MiB 或内容不完整", request_id=request_id)
                reusable = not response.will_close
                if accept != "application/json":
                    return result
                if headers.get("Accept-Encoding") == "gzip" and response.getheader("Content-Encoding") == "gzip":
                    try:
                        with gzip.GzipFile(fileobj=io.BytesIO(result)) as stream:
                            result = stream.read(300 * 1024 + 1)
                    except zlib.error:
                        # Only the SDK's own decoder can classify a corrupt response.
                        raise gzip.BadGzipFile("Invalid DEFLATE stream") from None
                    if len(result) > 300 * 1024:
                        raise HolaTransportError("共享内容超过限制", request_id=request_id)
                parsed = json.loads(result, parse_float=Decimal if target.startswith(self._prefix + "/api/fruit/") else float,
                                    object_pairs_hook=_json_object if self._session else None)
                if not isinstance(parsed, list if array else dict):
                    raise HolaTransportError("JSON 响应的结构不符合 API 契约", request_id=request_id)
                return parsed
        except (ConnectionError, TimeoutError, socket.gaierror, http.client.IncompleteRead):
            category = "network"
        except (OSError, EOFError, http.client.HTTPException, ValueError, RecursionError):
            # Do not retain a malformed response or network exception containing the token.
            category = "invalid_response"
        finally:
            self._release(connection, reusable)
        _remaining()
        raise HolaTransportError("网络连接失败或响应不完整，请先核对原操作结果", request_id=request_id, category=category)
