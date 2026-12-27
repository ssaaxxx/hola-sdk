"""Read-only access to DLC for the application launched by Hola Chat."""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import re
from threading import Lock
from typing import TYPE_CHECKING

from ._platform_store import _sku
from ._transport import HolaPlatformError, _remaining
from ._workflows import _AsyncResource, _async_method

if TYPE_CHECKING:
    from ._platform import _Pipe

_LIMIT = 50
_READ_SECONDS = 60


@dataclass(frozen=True, slots=True)
class DlcItem:
    """DLC 当前状态。解锁型可以直接使用时 installed 为真，只有可用的资源包有目录。"""

    id: str
    name: str
    kind: str
    owned: bool
    installed: bool
    install_path: str | None = field(repr=False)


def _invalid() -> HolaPlatformError:
    return HolaPlatformError("invalid_response", "DLC 响应不完整或与请求不符")


def _valid_directory(path: object) -> bool:
    return (isinstance(path, str) and re.fullmatch(r'[A-Za-z]:\\[^:*?"<>|\x00-\x1f\ud800-\udfff/]+', path) is not None
            and all(part and not part.endswith((".", " ")) for part in path[3:].split("\\")))


def _item(value: object) -> DlcItem:
    from ._platform import _check_line

    if not isinstance(value, dict) or value.keys() != {"id", "name", "kind", "owned", "installed", "installPath"}:
        raise _invalid()
    name, kind = value["name"], value["kind"]
    owned, installed, path = value["owned"], value["installed"], value["installPath"]
    if (not _sku(value["id"]) or not name or kind not in ("unlock", "resource")
            or type(owned) is not bool or type(installed) is not bool or installed and not owned):
        raise _invalid()
    try:
        _check_line(name, 40)
    except ValueError:
        raise _invalid() from None
    if len(name.encode("utf-16-le")) > 80:
        raise _invalid()
    if installed and kind == "resource":
        if not _valid_directory(path):
            raise _invalid()
    elif path is not None:
        raise _invalid()
    return DlcItem(value["id"], name, kind, owned, installed, path)


class _Dlc:
    def __init__(self, pipe: _Pipe):
        self._pipe = pipe
        self._pages = Lock()
        # Older hosts close the connection on unknown commands. Only the host checks ownership.
        self._supported = os.environ.get("HOLA_DLC_API") == "1"

    def _require_support(self) -> None:
        if not self._supported:
            raise HolaPlatformError("unsupported_version", "请从支持 DLC 的 Windows 版 Hola Chat 启动应用")

    def list(self) -> list[DlcItem]:
        """列出当前应用的 DLC。任一页读取失败都会抛出异常，请保留上一次完整结果。"""
        self._require_support()
        # The host stores one pagination cursor per pipe. Let single lookups interleave.
        while not self._pages.acquire(timeout=0.1):
            _remaining()
        try:
            return self._list_pages()
        finally:
            self._pages.release()

    def _list_pages(self) -> list[DlcItem]:
        rows: list[DlcItem] = []
        after = None
        while True:
            with self._pipe.exchange("dlc_list", timeout=_READ_SECONDS, after=after) as reply:
                items = reply.get("items")
                if (reply.keys() != {"v", "items", "next"} or not isinstance(items, list)
                        or (after is not None and not items) or len(rows) + len(items) > _LIMIT):
                    raise _invalid()
                for value in items:
                    row = _item(value)
                    if rows and row.id <= rows[-1].id:
                        raise _invalid()
                    rows.append(row)
                after = reply["next"]
                if after is None:
                    return rows
                if not items or after != rows[-1].id or len(rows) == _LIMIT:
                    raise _invalid()

    def _get(self, dlc_id: str) -> DlcItem | None:
        if not _sku(dlc_id):
            raise ValueError("请提供有效的 DLC 编号")
        self._require_support()
        with self._pipe.exchange("dlc_get", timeout=_READ_SECONDS, id=dlc_id) as reply:
            if reply.keys() != {"v", "item"}:
                raise _invalid()
            if reply["item"] is None:
                return None
            row = _item(reply["item"])
            if row.id != dlc_id:
                raise _invalid()
            return row

    def is_owned(self, dlc_id: str) -> bool:
        """当前账号是否拥有该 DLC。未知编号返回 False。"""
        item = self._get(dlc_id)
        return item is not None and item.owned

    def is_installed(self, dlc_id: str) -> bool:
        """当前版本能否使用该 DLC，包含已生效的解锁型内容。"""
        item = self._get(dlc_id)
        return item is not None and item.installed

    def get_install_path(self, dlc_id: str) -> str | None:
        """返回已安装且可用的资源包目录。其他情况返回 None，查询失败抛出异常。"""
        item = self._get(dlc_id)
        return item.install_path if item is not None else None


class _AsyncDlc(_AsyncResource[_Dlc]):
    list = _async_method(_Dlc.list)
    is_owned = _async_method(_Dlc.is_owned)
    is_installed = _async_method(_Dlc.is_installed)
    get_install_path = _async_method(_Dlc.get_install_path)
