# Auto-generated. Do not edit.

from __future__ import annotations

from decimal import Decimal
from collections.abc import AsyncIterator
from functools import cached_property
from typing import Self

from . import client as _sync, models
from ._workflows import _AsyncResource, _async_method, _run, _statement_pages, _wait_async


class AsyncBadges(_AsyncResource[_sync.Badges]):
    get = _async_method(_sync.Badges.get)


class AsyncBistro(_AsyncResource[_sync.Bistro]):
    get = _async_method(_sync.Bistro.get)
    execute = _async_method(_sync.Bistro.execute)


class AsyncCheckIn(_AsyncResource[_sync.CheckIn]):
    get_binding = _async_method(_sync.CheckIn.get_binding)
    get_calendar = _async_method(_sync.CheckIn.get_calendar)
    get_history = _async_method(_sync.CheckIn.get_history)
    create_makeup_batch = _async_method(_sync.CheckIn.create_makeup_batch)
    get_makeup_batch = _async_method(_sync.CheckIn.get_makeup_batch)
    get_quote = _async_method(_sync.CheckIn.get_quote)
    submit = _async_method(_sync.CheckIn.submit)


class AsyncCollections(_AsyncResource[_sync.Collections]):
    get_orders = _async_method(_sync.Collections.get_orders)
    create_order = _async_method(_sync.Collections.create_order)
    get_order = _async_method(_sync.Collections.get_order)

    def get_payment_url(self, order: models.CollectionResultOrder | models.CollectionOrderView) -> str:
        """从待支付订单生成本站付款链接，不发起请求。"""
        return self._sync.get_payment_url(order)


    async def wait_for_payment(self, order_no: str, *, expected_amount: int | Decimal, timeout: float = 60,
                               poll_interval: float = 2) -> models.CollectionOrderView:
        """按原单号和金额核对，等待期间不占用工作线程。"""
        return await _wait_async(self._sync.get_order, order_no, expected_amount, timeout, poll_interval)



class AsyncConversations(_AsyncResource[_sync.Conversations]):
    get = _async_method(_sync.Conversations.get)
    set_blocked = _async_method(_sync.Conversations.set_blocked)
    set_muted = _async_method(_sync.Conversations.set_muted)
    set_pinned = _async_method(_sync.Conversations.set_pinned)
    mark_read = _async_method(_sync.Conversations.mark_read)
    get_summary = _async_method(_sync.Conversations.get_summary)
    start_direct = _async_method(_sync.Conversations.start_direct)
    get_inbox = _async_method(_sync.Conversations.get_inbox)
    get_unread = _async_method(_sync.Conversations.get_unread)
    get_unread_count = _async_method(_sync.Conversations.get_unread_count)
    list_users = _async_method(_sync.Conversations.list_users)
    find_user = _async_method(_sync.Conversations.find_user)
    list = _async_method(_sync.Conversations.list)


class AsyncDrawing(_AsyncResource[_sync.Drawing]):
    list_rooms = _async_method(_sync.Drawing.list_rooms)
    create_room = _async_method(_sync.Drawing.create_room)
    get_options = _async_method(_sync.Drawing.get_options)
    get_room = _async_method(_sync.Drawing.get_room)
    get_canvas = _async_method(_sync.Drawing.get_canvas)
    execute = _async_method(_sync.Drawing.execute)
    get_heartbeat = _async_method(_sync.Drawing.get_heartbeat)
    send_ink = _async_method(_sync.Drawing.send_ink)


class AsyncFarm(_AsyncResource[_sync.Farm]):
    get = _async_method(_sync.Farm.get)
    get_atlas = _async_method(_sync.Farm.get_atlas)
    execute = _async_method(_sync.Farm.execute)
    get_inventory = _async_method(_sync.Farm.get_inventory)
    get_logs = _async_method(_sync.Farm.get_logs)
    get_neighbors = _async_method(_sync.Farm.get_neighbors)
    get_orders = _async_method(_sync.Farm.get_orders)
    get_order_history = _async_method(_sync.Farm.get_order_history)


class AsyncFishing(_AsyncResource[_sync.Fishing]):
    get = _async_method(_sync.Fishing.get)
    get_collection = _async_method(_sync.Fishing.get_collection)
    execute = _async_method(_sync.Fishing.execute)
    get_history = _async_method(_sync.Fishing.get_history)
    get_inventory = _async_method(_sync.Fishing.get_inventory)
    get_leaderboards = _async_method(_sync.Fishing.get_leaderboards)
    get_species_leaderboard = _async_method(_sync.Fishing.get_species_leaderboard)


class AsyncGroups(_AsyncResource[_sync.Groups]):
    create = _async_method(_sync.Groups.create)
    execute = _async_method(_sync.Groups.execute)
    update_member = _async_method(_sync.Groups.update_member)


class AsyncLeaderboards(_AsyncResource[_sync.Leaderboards]):
    get = _async_method(_sync.Leaderboards.get)


class AsyncMedia(_AsyncResource[_sync.Media]):
    get_file_access = _async_method(_sync.Media.get_file_access)
    download_file = _async_method(_sync.Media.download_file)
    download_file_to = _async_method(_sync.Media.download_file_to)
    upload_file = _async_method(_sync.Media.upload_file)
    upload_file_stream = _async_method(_sync.Media.upload_file_stream)
    get_quota = _async_method(_sync.Media.get_quota)
    list_stickers = _async_method(_sync.Media.list_stickers)
    set_sticker = _async_method(_sync.Media.set_sticker)
    upload_image = _async_method(_sync.Media.upload_image)
    upload_image_stream = _async_method(_sync.Media.upload_image_stream)
    get_image_access = _async_method(_sync.Media.get_image_access)
    download_image = _async_method(_sync.Media.download_image)
    download_image_to = _async_method(_sync.Media.download_image_to)


class AsyncMessages(_AsyncResource[_sync.Messages]):
    send_card = _async_method(_sync.Messages.send_card)
    deliver = _async_method(_sync.Messages.deliver)
    forward_bundle = _async_method(_sync.Messages.forward_bundle)
    forward = _async_method(_sync.Messages.forward)
    mark_mention_read = _async_method(_sync.Messages.mark_mention_read)
    get_many = _async_method(_sync.Messages.get_many)
    send = _async_method(_sync.Messages.send)
    get = _async_method(_sync.Messages.get)
    get_context = _async_method(_sync.Messages.get_context)
    set_reaction = _async_method(_sync.Messages.set_reaction)
    recall = _async_method(_sync.Messages.recall)
    get_red_packet_claims = _async_method(_sync.Messages.get_red_packet_claims)
    get_thread = _async_method(_sync.Messages.get_thread)
    vote = _async_method(_sync.Messages.vote)
    get_recalls = _async_method(_sync.Messages.get_recalls)
    get_timeline = _async_method(_sync.Messages.get_timeline)
    report = _async_method(_sync.Messages.report)
    send_image = _async_method(_sync.Messages.send_image)
    send_file = _async_method(_sync.Messages.send_file)
    send_uploaded_image = _async_method(_sync.Messages.send_uploaded_image)
    send_uploaded_file = _async_method(_sync.Messages.send_uploaded_file)
    send_sticker = _async_method(_sync.Messages.send_sticker)
    send_poll = _async_method(_sync.Messages.send_poll)
    send_rich_image = _async_method(_sync.Messages.send_rich_image)
    forward_image = _async_method(_sync.Messages.forward_image)
    forward_file = _async_method(_sync.Messages.forward_file)


class AsyncNotifications(_AsyncResource[_sync.Notifications]):
    set_wallet_delivery = _async_method(_sync.Notifications.set_wallet_delivery)
    set_wallet_threshold = _async_method(_sync.Notifications.set_wallet_threshold)
    set_muted = _async_method(_sync.Notifications.set_muted)
    mark_channel_read = _async_method(_sync.Notifications.mark_channel_read)
    set_topic = _async_method(_sync.Notifications.set_topic)
    mark_all_read = _async_method(_sync.Notifications.mark_all_read)
    mark_read = _async_method(_sync.Notifications.mark_read)
    list = _async_method(_sync.Notifications.list)


class AsyncProfile(_AsyncResource[_sync.Profile]):
    get = _async_method(_sync.Profile.get)


class AsyncScratch(_AsyncResource[_sync.Scratch]):
    get = _async_method(_sync.Scratch.get)
    list_games = _async_method(_sync.Scratch.list_games)
    list_tickets = _async_method(_sync.Scratch.list_tickets)
    buy_ticket = _async_method(_sync.Scratch.buy_ticket)
    get_ticket = _async_method(_sync.Scratch.get_ticket)
    reveal_ticket = _async_method(_sync.Scratch.reveal_ticket)


class AsyncSkins(_AsyncResource[_sync.Skins]):
    get_bubbles = _async_method(_sync.Skins.get_bubbles)
    equip_bubble = _async_method(_sync.Skins.equip_bubble)
    get_shop = _async_method(_sync.Skins.get_shop)
    checkout = _async_method(_sync.Skins.checkout)
    settle_gifts = _async_method(_sync.Skins.settle_gifts)
    get_history = _async_method(_sync.Skins.get_history)
    redeem = _async_method(_sync.Skins.redeem)


class AsyncWallet(_AsyncResource[_sync.Wallet]):
    read_balance = _async_method(_sync.Wallet.read_balance)
    cultivate = _async_method(_sync.Wallet.cultivate)
    get_statement = _async_method(_sync.Wallet.get_statement)

    async def iter_statement(self, *, start: str, end: str,
                             direction: str | None = None) -> AsyncIterator[models.FruitStatementItem]:
        """逐页异步读取同一快照的账单。"""
        pages = _statement_pages(self._sync.get_statement, start, end, direction)
        while (items := await _run(next, pages, None)) is not None:
            for item in items:
                yield item

    get = _async_method(_sync.Wallet.get)
    get_balance = _async_method(_sync.Wallet.get_balance)


class AsyncHolaClient:
    """在线程池中执行同步资源操作。async with 作用域内复用连接。"""

    def __init__(self, base_url: str, token: str, *, timeout: float | None = 60, max_read_retries: int = 0):
        self._client = _sync.HolaClient(base_url, token, timeout=timeout, max_read_retries=max_read_retries)

    async def __aenter__(self) -> Self:
        self._client.__enter__()
        return self

    async def __aexit__(self, *args: object) -> None:
        self._client.__exit__(*args)

    @cached_property
    def badges(self) -> AsyncBadges:
        return AsyncBadges(self._client.badges)

    @cached_property
    def bistro(self) -> AsyncBistro:
        return AsyncBistro(self._client.bistro)

    @cached_property
    def checkin(self) -> AsyncCheckIn:
        return AsyncCheckIn(self._client.checkin)

    @cached_property
    def collections(self) -> AsyncCollections:
        return AsyncCollections(self._client.collections)

    @cached_property
    def conversations(self) -> AsyncConversations:
        return AsyncConversations(self._client.conversations)

    @cached_property
    def drawing(self) -> AsyncDrawing:
        return AsyncDrawing(self._client.drawing)

    @cached_property
    def farm(self) -> AsyncFarm:
        return AsyncFarm(self._client.farm)

    @cached_property
    def fishing(self) -> AsyncFishing:
        return AsyncFishing(self._client.fishing)

    @cached_property
    def groups(self) -> AsyncGroups:
        return AsyncGroups(self._client.groups)

    @cached_property
    def leaderboards(self) -> AsyncLeaderboards:
        return AsyncLeaderboards(self._client.leaderboards)

    @cached_property
    def media(self) -> AsyncMedia:
        return AsyncMedia(self._client.media)

    @cached_property
    def messages(self) -> AsyncMessages:
        return AsyncMessages(self._client.messages)

    @cached_property
    def notifications(self) -> AsyncNotifications:
        return AsyncNotifications(self._client.notifications)

    @cached_property
    def profile(self) -> AsyncProfile:
        return AsyncProfile(self._client.profile)

    @cached_property
    def scratch(self) -> AsyncScratch:
        return AsyncScratch(self._client.scratch)

    @cached_property
    def skins(self) -> AsyncSkins:
        return AsyncSkins(self._client.skins)

    @cached_property
    def wallet(self) -> AsyncWallet:
        return AsyncWallet(self._client.wallet)
