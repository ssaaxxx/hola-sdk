"""High-level operations for one account, backed by one resource client."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Self

from ._chat import AsyncChats, AsyncUsers, Chats, Users
from ._commerce import AsyncPayments, AsyncWallet, Payments, Wallet
from ._farm import AsyncFarm, Farm
from ._operations import AsyncNotifications, Notifications
from ._transport import HolaOAuthError as _OAuthError
from ._workflows import _run
from .async_client import AsyncHolaClient
from .client import HolaClient


@dataclass(frozen=True, slots=True)
class HolaIdentity:
    """本站的用户标识和名称。账号绑定请使用站点与 id。"""

    id: str
    name: str


def _me(client: HolaClient) -> HolaIdentity:
    if client._oauth is None:
        raise ValueError("请使用应用授权登录，个人令牌可以调用 app.api.profile.get()")
    identity = client._request("GET", "/oauth/me")
    name = identity.get("name")
    if identity.get("id") != client._oauth.user_id or not isinstance(name, str) or not name.strip():
        raise _OAuthError("invalid_response", "身份与授权账号不符或响应不完整")
    return HolaIdentity(client._oauth.user_id, name)


def _revoke(client: HolaClient) -> None:
    if client._oauth is None:
        raise ValueError("仅可撤销当前应用授权，个人令牌请在开发者中心管理")
    client._oauth.revoke()


class HolaApp:
    """按会话、订单和地块操作。需要完整接口参数时使用 app.api。"""

    def __init__(self, base_url: str, token: str, *, timeout: float | None = 60, max_read_retries: int = 0):
        self._api = HolaClient(base_url, token, timeout=timeout, max_read_retries=max_read_retries)
        self.chats = Chats(self._api)
        self.users = Users(self._api)
        self.payments = Payments(self._api.collections)
        self.wallet = Wallet(self._api.wallet)
        self.farm = Farm(self._api.farm)
        self.notifications = Notifications(self._api.notifications)

    @property
    def api(self) -> HolaClient:
        return self._api

    def me(self) -> HolaIdentity:
        """读取当前应用获准访问的账号标识和名称。"""
        return _me(self.api)

    def revoke(self) -> None:
        """撤销当前应用授权。退出 with 不会自动撤销。"""
        _revoke(self.api)

    def __enter__(self) -> Self:
        self.api.__enter__()
        return self

    def __exit__(self, *args: object) -> None:
        self.api.__exit__(*args)


class AsyncHolaApp:
    """高层异步入口。async with 作用域内与 app.api 共享连接。"""

    def __init__(self, base_url: str, token: str, *, timeout: float | None = 60, max_read_retries: int = 0):
        self._api = AsyncHolaClient(base_url, token, timeout=timeout, max_read_retries=max_read_retries)
        client = self._api._client
        self.chats = AsyncChats(Chats(client))
        self.users = AsyncUsers(Users(client))
        self.payments = AsyncPayments(Payments(client.collections))
        self.wallet = AsyncWallet(Wallet(client.wallet))
        self.farm = AsyncFarm(Farm(client.farm))
        self.notifications = AsyncNotifications(Notifications(client.notifications))

    @property
    def api(self) -> AsyncHolaClient:
        return self._api

    async def me(self) -> HolaIdentity:
        """读取当前应用获准访问的账号标识和名称。"""
        return await _run(_me, self.api._client)

    async def revoke(self) -> None:
        """撤销当前应用授权。退出 async with 不会自动撤销。"""
        await _run(_revoke, self.api._client)

    async def __aenter__(self) -> Self:
        await self.api.__aenter__()
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.api.__aexit__(*args)
