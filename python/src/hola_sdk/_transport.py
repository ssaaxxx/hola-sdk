"""Shared synchronous HTTP transport. Each call makes exactly one site request."""

import http.client
import ipaddress
import json
import math
import re
from urllib.parse import quote, unquote, urlencode, urlsplit
from typing import Any


_MAX_RESPONSE_BYTES = 32 * 1024 * 1024


class HolaError(Exception):
    """一次 API 请求失败。读取业务结果时仍需核对成功响应中的状态。"""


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
        super().__init__(f"HTTP {status_code} {code or ''} {message}")


class HolaTransportError(HolaError):
    """网络错误或响应格式异常。写操作可能已经生效。"""

    def __init__(self, message: str, *, request_id: str | None = None):
        self.request_id = request_id
        super().__init__(message)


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
        local = ipaddress.ip_address(host).is_loopback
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


class _Transport:
    def __init__(self, base_url: str, token: str, *, timeout: float | None = 60):
        """传入站点地址及个人令牌。timeout 为单次网络操作的秒数，None 取消超时。"""
        self._scheme, self._host, self._port, self._prefix = _site(base_url)
        if not isinstance(token, str) or not re.fullmatch(r"[A-Za-z0-9._~+/-]+=*", token):
            raise ValueError("请传入个人 API 令牌原文，省略 Bearer 前缀")
        if timeout is not None and (not math.isfinite(timeout) or timeout <= 0):
            raise ValueError("timeout 必须是正数或 None")
        self._token = token
        self._timeout = timeout

    def _redact(self, text: str | None) -> str | None:
        return text.replace(self._token, "***") if text else None

    def _api_error(self, response: http.client.HTTPResponse, data: bytes) -> HolaApiError:
        try:
            payload = json.loads(data)
        except (ValueError, RecursionError):
            payload = None

        def field(name: str, fallback: str | None = None) -> str | None:
            text = payload.get(name) if isinstance(payload, dict) else None
            if not isinstance(text, str) or not text:
                text = fallback
            return self._redact(text)

        submitted = payload.get("submitted") if isinstance(payload, dict) else None
        return HolaApiError(
            response.status, code=field("code"), message=field("message") or "请求未成功",
            request_id=field("requestId", response.getheader("X-Request-Id")),
            error_field=field("errorField"), retry_after=self._redact(response.getheader("Retry-After")),
            submitted=submitted if isinstance(submitted, bool) else None,
        )

    def _request(self, method: str, path: str, *, query: dict[str, object] | None = None,
                 body: object = None, content_type: str | None = None,
                 accept: str = "application/json", statuses: tuple[int, ...] = (200,),
                 array: bool = False) -> Any:
        target = self._prefix + path
        if query and (encoded := _query(query)):
            target += "?" + encoded
        headers = {"Authorization": "Bearer " + self._token, "Accept": accept}
        data: bytes | None = None
        if content_type is not None:
            headers["Content-Type"] = content_type
            if content_type == "application/json":
                if not isinstance(body, dict):
                    raise TypeError("JSON 请求正文必须是字典")
                data = json.dumps(body, ensure_ascii=False, allow_nan=False).encode("utf-8")
            elif isinstance(body, bytes):
                data = body
            else:
                raise TypeError("二进制请求正文必须为 bytes")

        # Direct HTTP connections deliberately have no redirect, cookie or retry handler.
        connect = http.client.HTTPSConnection if self._scheme == "https" else http.client.HTTPConnection
        connection = connect(self._host, self._port, timeout=self._timeout)
        connection.set_debuglevel(0)
        request_id = None
        try:
            connection.request(method, target, body=data, headers=headers)
            with connection.getresponse() as response:
                request_id = self._redact(response.getheader("X-Request-Id"))
                if not 200 <= response.status < 300:
                    raise self._api_error(response, response.read(64 * 1024))
                if response.status not in statuses:
                    raise HolaTransportError("成功响应的状态不符合 API 契约", request_id=request_id)
                if response.status == 204:
                    return None
                if response.headers.get_content_type() != accept:
                    raise HolaTransportError("成功响应的内容类型不符合 API 契约", request_id=request_id)
                length = response.length
                result = response.read(_MAX_RESPONSE_BYTES + 1)
                if len(result) > _MAX_RESPONSE_BYTES or (length is not None and length != len(result)):
                    raise HolaTransportError("响应超过 32 MiB 或内容不完整", request_id=request_id)
                if accept != "application/json":
                    return result
                parsed = json.loads(result)
                if not isinstance(parsed, list if array else dict):
                    raise HolaTransportError("JSON 响应的结构不符合 API 契约", request_id=request_id)
                return parsed
        except (OSError, http.client.HTTPException, ValueError, RecursionError):
            # Do not retain a malformed response or network exception containing the token.
            pass
        finally:
            connection.close()
        raise HolaTransportError("网络连接失败或响应不完整，请先核对原操作结果", request_id=request_id)
