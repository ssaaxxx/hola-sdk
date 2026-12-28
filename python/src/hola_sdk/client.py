# Auto-generated. Do not edit.

from __future__ import annotations

from decimal import Decimal
from collections.abc import Callable, Iterable, Iterator
from functools import cached_property
from typing import BinaryIO, Literal, cast

from . import models
from ._cards import _Cards
from ._helpers import _fruit, _integer, _message_ids, _Unset
from ._streams import _Transfer
from ._transport import _Transport, _segment
from ._workflows import _payment_url, _statement_pages, _wait_for_payment

API_VERSION = "2026-12-29"


class _Resource:
    def __init__(self, client: _Transport):
        self._client = cast(HolaClient, client)


class Badges(_Resource):

    def get(self) -> models.BadgePage:
        """读取自己的勋章和展示设置。GET /api/badges/me（badges）。"""
        return cast(models.BadgePage, self._client._request(
            "GET", "/api/badges/me",
        ))


class Bistro(_Resource):

    def get(self) -> models.BistroHome:
        """查看我的果果小馆。GET /api/games/bistro（bistro）。"""
        return cast(models.BistroHome, self._client._request(
            "GET", "/api/games/bistro",
        ))

    def execute(
        self,
        *,
        operation_id: str,
        action: str,
        target: str,
        offer: str | None | _Unset = _Unset.OMIT,
        lots: list[str] | _Unset = _Unset.OMIT,
        dish: str | None | _Unset = _Unset.OMIT,
        heat_changes: list[str | int] | _Unset = _Unset.OMIT,
    ) -> models.BistroResult:
        """记录稀客初见、下厨和上菜。POST /api/games/bistro/commands（bistro）。"""
        payload: models.BistroCommand = {"operationId": operation_id, "action": action, "target": target}
        if offer is not _Unset.OMIT:
            payload["offer"] = offer
        if lots is not _Unset.OMIT:
            payload["lots"] = lots
        if dish is not _Unset.OMIT:
            payload["dish"] = dish
        if heat_changes is not _Unset.OMIT:
            payload["heatChanges"] = heat_changes
        return cast(models.BistroResult, self._client._request(
            "POST", "/api/games/bistro/commands",
            body=payload,
            content_type="application/json",
        ))


class CheckIn(_Resource):

    def get_binding(self) -> models.CheckInBindingItem | None:
        """读取当前账号签到绑定。GET /api/checkin/binding（checkin）。"""
        return cast(models.CheckInBindingItem | None, self._client._request(
            "GET", "/api/checkin/binding",
            statuses=(200, 204),
        ))

    def get_calendar(self) -> models.CheckInCalendar:
        """读取个人签到日历和报价。GET /api/checkin/calendar（checkin）。"""
        return cast(models.CheckInCalendar, self._client._request(
            "GET", "/api/checkin/calendar",
        ))

    def get_history(self, *, page: str | int | None = None) -> models.CheckInHistoryPage:
        """查看个人签到历史。GET /api/checkin/history（checkin）。"""
        return cast(models.CheckInHistoryPage, self._client._request(
            "GET", "/api/checkin/history",
            query={"page": page},
        ))

    def create_makeup_batch(
        self,
        *,
        operation_id: str,
        entries: list[models.MakeUpBatchRequestEntriesItem],
        expected_total: str | int,
    ) -> models.MakeUpBatchReceipt:
        """确认整单批量补签。POST /api/checkin/makeup-batches（checkin）。"""
        payload: models.MakeUpBatchRequest = {"operationId": operation_id, "entries": entries, "expectedTotal": expected_total}
        return cast(models.MakeUpBatchReceipt, self._client._request(
            "POST", "/api/checkin/makeup-batches",
            body=payload,
            content_type="application/json",
        ))

    def get_makeup_batch(self, batch_id: str) -> models.MakeUpBatchReceipt:
        """查看个人补签单处理结果。GET /api/checkin/makeup-batches/{id}（checkin）。"""
        return cast(models.MakeUpBatchReceipt, self._client._request(
            "GET", f"/api/checkin/makeup-batches/{_segment(batch_id)}",
        ))

    def get_quote(
        self,
        *,
        target_date: str,
        target_time: str | None = None,
        is_make_up: bool | None = None,
    ) -> models.CheckInQuote:
        """计算签到或补签费用。GET /api/checkin/quote（checkin）。"""
        return cast(models.CheckInQuote, self._client._request(
            "GET", "/api/checkin/quote",
            query={"targetDate": target_date, "targetTime": target_time, "isMakeUp": is_make_up},
        ))

    def submit(
        self,
        *,
        target_date: str | None,
        target_time: str | None,
        make_up_confirmed: bool,
        operation_id: str,
        expected_fruit_cost: str | int,
    ) -> models.CheckInResult:
        """提交签到请求。POST /api/checkin/requests（checkin）。"""
        payload: models.CheckInRequest = {"targetDate": target_date, "targetTime": target_time, "makeUpConfirmed": make_up_confirmed, "operationId": operation_id, "expectedFruitCost": expected_fruit_cost}
        return cast(models.CheckInResult, self._client._request(
            "POST", "/api/checkin/requests",
            body=payload,
            content_type="application/json",
        ))


class Collections(_Resource):

    def get_orders(self, *, order_nos: str) -> list[models.CollectionOrderView]:
        """批量核对收款订单。GET /api/fruit/collections/orders（collections）。"""
        return cast(list[models.CollectionOrderView], self._client._request(
            "GET", "/api/fruit/collections/orders",
            query={"orderNos": order_nos},
            array=True,
        ))

    def create_order(self, *, order_no: str, amount: int | Decimal | str, purpose: str) -> models.CollectionResult:
        """创建单次果果收款码。POST /api/fruit/collections/orders（collections）。"""
        payload: models.CollectionOrderRequest = {"orderNo": order_no, "amount": amount, "purpose": purpose}
        return cast(models.CollectionResult, self._client._request(
            "POST", "/api/fruit/collections/orders",
            body=payload,
            content_type="application/json",
        ))

    def get_order(self, order_no: str) -> models.CollectionOrderView:
        """按原订单号核对收款结果。GET /api/fruit/collections/orders/{orderNo}（collections）。"""
        return cast(models.CollectionOrderView, self._client._request(
            "GET", f"/api/fruit/collections/orders/{_segment(order_no)}",
        ))

    def get_payment_url(self, order: models.CollectionResultOrder | models.CollectionOrderView) -> str:
        """从待支付订单生成本站付款链接，不发起请求。"""
        return _payment_url(self._client._root, order)

    def wait_for_payment(self, order_no: str, *, expected_amount: int | Decimal, timeout: float = 60,
                         poll_interval: float = 2) -> models.CollectionOrderView:
        """按原单号和金额核对，返回 paid、expired 或 disabled。超时抛出 TimeoutError。"""
        return _wait_for_payment(self.get_order, order_no, expected_amount, timeout, poll_interval)


class Conversations(_Resource):

    def get(
        self,
        conversation_id: str,
        *,
        before: str | int | None = None,
        after: str | int | None = None,
        take: str | int | None = None,
    ) -> models.ConversationDetail:
        """读取可见聊天窗口。GET /api/messaging/conversations/{id}（chat）。"""
        return cast(models.ConversationDetail, self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}",
            query={"before": before, "after": after, "take": take},
        ))

    def set_blocked(self, conversation_id: str, *, enabled: bool) -> None:
        """设置私聊屏蔽。PUT /api/messaging/conversations/{id}/blocked（chat）。"""
        payload: models.ConversationFlagBody = {"enabled": enabled}
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/blocked",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def set_muted(self, conversation_id: str, *, enabled: bool) -> None:
        """设置会话免打扰。PUT /api/messaging/conversations/{id}/muted（chat）。"""
        payload: models.ConversationFlagBody = {"enabled": enabled}
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/muted",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def set_pinned(self, conversation_id: str, *, enabled: bool) -> None:
        """设置会话置顶。PUT /api/messaging/conversations/{id}/pinned（chat）。"""
        payload: models.ConversationFlagBody = {"enabled": enabled}
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/pinned",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def mark_read(
        self,
        conversation_id: str,
        *,
        sequence: str | int,
        include_mentions: bool | _Unset = _Unset.OMIT,
    ) -> None:
        """推进已读游标。PUT /api/messaging/conversations/{id}/read（chat）。"""
        payload: models.ReadConversationBody = {"sequence": sequence}
        if include_mentions is not _Unset.OMIT:
            payload["includeMentions"] = include_mentions
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/read",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def get_summary(self, conversation_id: str) -> models.ConversationIdentity:
        """读取当前会话身份。GET /api/messaging/conversations/{id}/summary（chat）。"""
        return cast(models.ConversationIdentity, self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/summary",
        ))

    def start_direct(self, *, other_id: str) -> models.ConversationReference:
        """发起私聊。POST /api/messaging/direct-conversations（chat）。"""
        payload: models.MessagingStartDirectRequest = {"otherId": other_id}
        return cast(models.ConversationReference, self._client._request(
            "POST", "/api/messaging/direct-conversations",
            body=payload,
            content_type="application/json",
        ))

    def get_inbox(self, *, take: str | int | None = None, skip: str | int | None = None) -> models.MessagingInbox:
        """读取会话与未读计数。GET /api/messaging/inbox（chat）。"""
        return cast(models.MessagingInbox, self._client._request(
            "GET", "/api/messaging/inbox",
            query={"take": take, "skip": skip},
        ))

    def get_unread(self) -> models.MessagingUnreadCount:
        """读取自己的总未读数。GET /api/messaging/unread（chat）。"""
        return cast(models.MessagingUnreadCount, self._client._request(
            "GET", "/api/messaging/unread",
        ))

    def get_unread_count(self) -> int:
        """查询总未读数，包含授权范围内未静音的通知。"""
        return _integer(self.get_unread().get("unread"), "未读数")

    def list_users(self, *, search: str | None = None) -> list[models.MessageUser]:
        """搜索可聊天的用户。GET /api/messaging/users（chat）。"""
        return cast(list[models.MessageUser], self._client._request(
            "GET", "/api/messaging/users",
            query={"search": search},
            array=True,
        ))

    def find_user(self, *, user_name: str) -> models.MessageUser:
        """按完整账号名查找聊天对象。GET /api/messaging/users/by-name（chat）。"""
        return cast(models.MessageUser, self._client._request(
            "GET", "/api/messaging/users/by-name",
            query={"userName": user_name},
        ))

    def list(self, *, take: str | int | None = None, skip: str | int | None = None) -> list[models.ConversationSummary]:
        """分页读取会话摘要。GET /api/messaging/conversations（chat）。"""
        return cast(list[models.ConversationSummary], self._client._request(
            "GET", "/api/messaging/conversations",
            query={"take": take, "skip": skip},
            array=True,
        ))


class Drawing(_Resource):

    def list_rooms(self) -> list[models.DrawingRoomSummary]:
        """小游戏房间大厅。GET /api/games/draw/rooms（draw）。"""
        return cast(list[models.DrawingRoomSummary], self._client._request(
            "GET", "/api/games/draw/rooms",
            array=True,
        ))

    def create_room(
        self,
        *,
        operation_id: str,
        name: str,
        mode: str,
        drawing_seconds: str | int | _Unset = _Unset.OMIT,
        rounds: str | int | _Unset = _Unset.OMIT,
        word_pack: str | _Unset = _Unset.OMIT,
        difficulty: str | _Unset = _Unset.OMIT,
    ) -> models.DrawingRoomView:
        """创建你画我猜房间。POST /api/games/draw/rooms（draw）。"""
        payload: models.CreateDrawingRoom = {"operationId": operation_id, "name": name, "mode": mode}
        if drawing_seconds is not _Unset.OMIT:
            payload["drawingSeconds"] = drawing_seconds
        if rounds is not _Unset.OMIT:
            payload["rounds"] = rounds
        if word_pack is not _Unset.OMIT:
            payload["wordPack"] = word_pack
        if difficulty is not _Unset.OMIT:
            payload["difficulty"] = difficulty
        return cast(models.DrawingRoomView, self._client._request(
            "POST", "/api/games/draw/rooms",
            body=payload,
            content_type="application/json",
        ))

    def get_options(self) -> models.DrawingOptions:
        """读取绘画题库与难度选项。GET /api/games/draw/rooms/options（draw）。"""
        return cast(models.DrawingOptions, self._client._request(
            "GET", "/api/games/draw/rooms/options",
        ))

    def get_room(self, code: str) -> models.DrawingRoomView:
        """读取本人房间状态。GET /api/games/draw/rooms/{code}（draw）。"""
        return cast(models.DrawingRoomView, self._client._request(
            "GET", f"/api/games/draw/rooms/{_segment(code)}",
        ))

    def get_canvas(self, code: str, canvas_id: str) -> models.DrawingCanvasView:
        """读取获授权的画板。GET /api/games/draw/rooms/{code}/canvases/{canvasId}（draw）。"""
        return cast(models.DrawingCanvasView, self._client._request(
            "GET", f"/api/games/draw/rooms/{_segment(code)}/canvases/{_segment(canvas_id)}",
        ))

    def execute(
        self,
        code: str,
        *,
        operation_id: str,
        action: str,
        phase_id: str | None | _Unset = _Unset.OMIT,
        text: str | None | _Unset = _Unset.OMIT,
        ready: bool | _Unset = _Unset.OMIT,
    ) -> models.DrawingRoomView:
        """加入、准备和推进绘画游戏。POST /api/games/draw/rooms/{code}/commands（draw）。"""
        payload: models.DrawingCommand = {"operationId": operation_id, "action": action}
        if phase_id is not _Unset.OMIT:
            payload["phaseId"] = phase_id
        if text is not _Unset.OMIT:
            payload["text"] = text
        if ready is not _Unset.OMIT:
            payload["ready"] = ready
        return cast(models.DrawingRoomView, self._client._request(
            "POST", f"/api/games/draw/rooms/{_segment(code)}/commands",
            body=payload,
            content_type="application/json",
        ))

    def get_heartbeat(self, code: str) -> models.DrawingHeartbeat:
        """校验房间和可见画板版本。GET /api/games/draw/rooms/{code}/heartbeat（draw）。"""
        return cast(models.DrawingHeartbeat, self._client._request(
            "GET", f"/api/games/draw/rooms/{_segment(code)}/heartbeat",
        ))

    def send_ink(
        self,
        code: str,
        *,
        operation_id: str,
        phase_id: str,
        canvas_id: str,
        action: str,
        stroke_id: str | None | _Unset = _Unset.OMIT,
        color: str | None | _Unset = _Unset.OMIT,
        width: str | int | _Unset = _Unset.OMIT,
        points: list[models.DrawingCanvasViewStrokesItemPointsItem] | None | _Unset = _Unset.OMIT,
    ) -> models.DrawingCanvasChange:
        """同步画笔、撤销与清空。POST /api/games/draw/rooms/{code}/ink（draw）。"""
        payload: models.DrawingInkRequest = {"operationId": operation_id, "phaseId": phase_id, "canvasId": canvas_id, "action": action}
        if stroke_id is not _Unset.OMIT:
            payload["strokeId"] = stroke_id
        if color is not _Unset.OMIT:
            payload["color"] = color
        if width is not _Unset.OMIT:
            payload["width"] = width
        if points is not _Unset.OMIT:
            payload["points"] = points
        return cast(models.DrawingCanvasChange, self._client._request(
            "POST", f"/api/games/draw/rooms/{_segment(code)}/ink",
            body=payload,
            content_type="application/json",
        ))


class Farm(_Resource):

    def get(self, *, owner_id: str | None = None) -> models.FarmSnapshot:
        """读取自己或邻居的农场。GET /api/farm（farm）。"""
        return cast(models.FarmSnapshot, self._client._request(
            "GET", "/api/farm",
            query={"ownerId": owner_id},
        ))

    def get_atlas(self) -> models.FarmAtlasView:
        """查看我的农场作物图鉴和参考单价。GET /api/farm/atlas（farm）。"""
        return cast(models.FarmAtlasView, self._client._request(
            "GET", "/api/farm/atlas",
        ))

    def execute(
        self,
        *,
        operation_id: str,
        version: str | int,
        action: models.FarmAction,
        target_user_id: str | None | _Unset = _Unset.OMIT,
        item_id: str | None | _Unset = _Unset.OMIT,
        crop_code: str | None | _Unset = _Unset.OMIT,
        sale_group: models.FarmCommandSaleGroup | None | _Unset = _Unset.OMIT,
        sell_all: bool | _Unset = _Unset.OMIT,
        expected_sale: models.FarmCommandExpectedSale | None | _Unset = _Unset.OMIT,
        expected_catch_percent: str | int | None | _Unset = _Unset.OMIT,
        expected_level: str | int | None | _Unset = _Unset.OMIT,
        preserve_order_produce: bool | _Unset = _Unset.OMIT,
        slots: list[str | int] | _Unset = _Unset.OMIT,
        item_ids: list[str] | _Unset = _Unset.OMIT,
        quantity: str | int | _Unset = _Unset.OMIT,
        layout: models.FarmCommandLayout | None | _Unset = _Unset.OMIT,
    ) -> models.FarmResult:
        """执行农场操作。POST /api/farm/commands（farm）。"""
        if not action:
            raise ValueError("请明确指定 action")
        if version is None:
            raise ValueError("请传入已确认的农场规则版本")
        payload: models.FarmCommand = {"operationId": operation_id, "version": version, "action": action}
        if target_user_id is not _Unset.OMIT:
            payload["targetUserId"] = target_user_id
        if item_id is not _Unset.OMIT:
            payload["itemId"] = item_id
        if crop_code is not _Unset.OMIT:
            payload["cropCode"] = crop_code
        if sale_group is not _Unset.OMIT:
            payload["saleGroup"] = sale_group
        if sell_all is not _Unset.OMIT:
            payload["sellAll"] = sell_all
        if expected_sale is not _Unset.OMIT:
            payload["expectedSale"] = expected_sale
        if expected_catch_percent is not _Unset.OMIT:
            payload["expectedCatchPercent"] = expected_catch_percent
        if expected_level is not _Unset.OMIT:
            payload["expectedLevel"] = expected_level
        if preserve_order_produce is not _Unset.OMIT:
            payload["preserveOrderProduce"] = preserve_order_produce
        if slots is not _Unset.OMIT:
            payload["slots"] = slots
        if item_ids is not _Unset.OMIT:
            payload["itemIds"] = item_ids
        if quantity is not _Unset.OMIT:
            payload["quantity"] = quantity
        if layout is not _Unset.OMIT:
            payload["layout"] = layout
        return cast(models.FarmResult, self._client._request(
            "POST", "/api/farm/commands",
            body=payload,
            content_type="application/json",
        ))

    def get_inventory(self, *, page: str | int | None = None) -> models.FarmInventoryPage:
        """分页读取自己的农场仓库。GET /api/farm/inventory（farm）。"""
        return cast(models.FarmInventoryPage, self._client._request(
            "GET", "/api/farm/inventory",
            query={"page": page},
        ))

    def get_logs(self, *, page: str | int | None = None, category: str | None = None) -> models.FarmLogs:
        """分页读取自己的农场记录。GET /api/farm/logs（farm）。"""
        return cast(models.FarmLogs, self._client._request(
            "GET", "/api/farm/logs",
            query={"page": page, "category": category},
        ))

    def get_neighbors(
        self,
        *,
        search: str | None = None,
        page: str | int | None = None,
        following_only: bool | None = None,
    ) -> models.FarmNeighbors:
        """查找农场邻居。GET /api/farm/neighbors（farm）。"""
        return cast(models.FarmNeighbors, self._client._request(
            "GET", "/api/farm/neighbors",
            query={"search": search, "page": page, "followingOnly": following_only},
        ))

    def get_orders(self) -> models.FarmOrderPage:
        """读取自己的农场订单板。GET /api/farm/orders（farm）。"""
        return cast(models.FarmOrderPage, self._client._request(
            "GET", "/api/farm/orders",
        ))

    def get_order_history(self, *, page: str | int | None = None) -> models.FarmOrderHistory:
        """读取已完成的农场订单。GET /api/farm/orders/history（farm）。"""
        return cast(models.FarmOrderHistory, self._client._request(
            "GET", "/api/farm/orders/history",
            query={"page": page},
        ))


class Fishing(_Resource):

    def get(self) -> models.FishingHome:
        """读取渔场、区域时段与当前鱼竿。GET /api/fishing（fishing）。"""
        return cast(models.FishingHome, self._client._request(
            "GET", "/api/fishing",
        ))

    def get_collection(self) -> models.FishingCollection:
        """读取鱼类图鉴与个人纪录。GET /api/fishing/collection（fishing）。"""
        return cast(models.FishingCollection, self._client._request(
            "GET", "/api/fishing/collection",
        ))

    def execute(
        self,
        *,
        operation_id: str,
        action: models.FishingAction,
        version: str | int | _Unset = _Unset.OMIT,
        id: str | None | _Unset = _Unset.OMIT,
        region: str | None | _Unset = _Unset.OMIT,
        spot: str | None | _Unset = _Unset.OMIT,
        bait: str | None | _Unset = _Unset.OMIT,
        practice: bool | _Unset = _Unset.OMIT,
        charge_ticks: str | int | _Unset = _Unset.OMIT,
        hook_at_ms: str | int | _Unset = _Unset.OMIT,
        duration_ticks: str | int | _Unset = _Unset.OMIT,
        inputs: list[models.FishingCommandInputsItem] | _Unset = _Unset.OMIT,
        locked: bool | _Unset = _Unset.OMIT,
        sell_all: bool | _Unset = _Unset.OMIT,
        expected_sale: models.FishingCommandExpectedSale | None | _Unset = _Unset.OMIT,
        expected_level: str | int | None | _Unset = _Unset.OMIT,
    ) -> models.FishingResult:
        """抛竿、收线、售鱼和升级鱼竿。POST /api/fishing/commands（fishing）。"""
        if not action:
            raise ValueError("请明确指定 action")
        if action in ("Begin", "UpgradeRod") and (version is _Unset.OMIT or version is None):
            raise ValueError("请传入已确认的渔场规则版本")
        payload: models.FishingCommand = {"operationId": operation_id, "action": action}
        if version is not _Unset.OMIT:
            payload["version"] = version
        if id is not _Unset.OMIT:
            payload["id"] = id
        if region is not _Unset.OMIT:
            payload["region"] = region
        if spot is not _Unset.OMIT:
            payload["spot"] = spot
        if bait is not _Unset.OMIT:
            payload["bait"] = bait
        if practice is not _Unset.OMIT:
            payload["practice"] = practice
        if charge_ticks is not _Unset.OMIT:
            payload["chargeTicks"] = charge_ticks
        if hook_at_ms is not _Unset.OMIT:
            payload["hookAtMs"] = hook_at_ms
        if duration_ticks is not _Unset.OMIT:
            payload["durationTicks"] = duration_ticks
        if inputs is not _Unset.OMIT:
            payload["inputs"] = inputs
        if locked is not _Unset.OMIT:
            payload["locked"] = locked
        if sell_all is not _Unset.OMIT:
            payload["sellAll"] = sell_all
        if expected_sale is not _Unset.OMIT:
            payload["expectedSale"] = expected_sale
        if expected_level is not _Unset.OMIT:
            payload["expectedLevel"] = expected_level
        return cast(models.FishingResult, self._client._request(
            "POST", "/api/fishing/commands",
            body=payload,
            content_type="application/json",
        ))

    def get_history(self, *, page: str | int | None = None, filter: str | None = None) -> models.FishingHistory:
        """分页读取本人垂钓记录。GET /api/fishing/history（fishing）。"""
        return cast(models.FishingHistory, self._client._request(
            "GET", "/api/fishing/history",
            query={"page": page, "filter": filter},
        ))

    def get_inventory(self, *, page: str | int | None = None, filter: str | None = None) -> models.FishingInventory:
        """分页读取本人鱼篓。GET /api/fishing/inventory（fishing）。"""
        return cast(models.FishingInventory, self._client._request(
            "GET", "/api/fishing/inventory",
            query={"page": page, "filter": filter},
        ))

    def get_leaderboards(
        self,
        *,
        board: str | None = None,
        metric: str | None = None,
        period: str | None = None,
        fish: str | None = None,
        page: str | int | None = None,
    ) -> models.FishingLeaderboard:
        """读取渔获榜或单鱼种鱼王榜。GET /api/fishing/leaderboards（fishing）。"""
        return cast(models.FishingLeaderboard, self._client._request(
            "GET", "/api/fishing/leaderboards",
            query={"board": board, "metric": metric, "period": period, "fish": fish, "page": page},
        ))

    def get_species_leaderboard(self, *, metric: str | None = None, period: str | None = None) -> models.FishingKings:
        """读取全部鱼种及鱼王榜首。GET /api/fishing/leaderboards/species（fishing）。"""
        return cast(models.FishingKings, self._client._request(
            "GET", "/api/fishing/leaderboards/species",
            query={"metric": metric, "period": period},
        ))


class Groups(_Resource):

    def create(self, *, name: str, invited: list[str]) -> models.ConversationReference:
        """创建群聊。POST /api/messaging/groups（chat）。"""
        payload: models.MessagingCreateGroupRequest = {"name": name, "invited": invited}
        return cast(models.ConversationReference, self._client._request(
            "POST", "/api/messaging/groups",
            body=payload,
            content_type="application/json",
        ))

    def execute(self, group_id: str, *, action: str, value: str | _Unset = _Unset.OMIT) -> None:
        """执行群管理操作。POST /api/messaging/groups/{id}/actions（chat）。"""
        payload: models.GroupActionBody = {"action": action}
        if value is not _Unset.OMIT:
            payload["value"] = value
        self._client._request(
            "POST", f"/api/messaging/groups/{_segment(group_id)}/actions",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def update_member(
        self,
        group_id: str,
        user_id: str,
        *,
        action: str,
        value: str,
        joined_sequence: str | int,
        version: str | int,
    ) -> None:
        """修改群成员设置。PUT /api/messaging/groups/{id}/members/{userId}/settings（chat）。"""
        payload: models.GroupMemberSettingsBody = {"action": action, "value": value, "joinedSequence": joined_sequence, "version": version}
        self._client._request(
            "PUT", f"/api/messaging/groups/{_segment(group_id)}/members/{_segment(user_id)}/settings",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )


class Leaderboards(_Resource):

    def get(
        self,
        *,
        board: str | None = None,
        period: str | None = None,
        page: str | int | None = None,
    ) -> models.LeaderboardPage:
        """读取小游戏及果果余额排行榜。GET /api/leaderboards（rank）。"""
        return cast(models.LeaderboardPage, self._client._request(
            "GET", "/api/leaderboards",
            query={"board": board, "period": period, "page": page},
        ))


class Media(_Resource):

    def get_file_access(self, media_id: str, *, message_id: str) -> models.ChatMediaAccess:
        """申请文件下载地址。GET /api/messaging/media/files/{mediaId}/access（chat）。"""
        return cast(models.ChatMediaAccess, self._client._request(
            "GET", f"/api/messaging/media/files/{_segment(media_id)}/access",
            query={"messageId": message_id},
        ))

    def download_file(self, media_id: str, *, message_id: str) -> bytes:
        """下载站内文件。GET /api/messaging/media/files/{mediaId}/content（chat）。"""
        return cast(bytes, self._client._request(
            "GET", f"/api/messaging/media/files/{_segment(media_id)}/content",
            query={"messageId": message_id},
            accept="application/octet-stream",
        ))

    def download_file_to(
        self,
        media_id: str,
        *,
        message_id: str,
        stream: BinaryIO,
        progress: Callable[[int], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> int:
        """下载站内文件。GET /api/messaging/media/files/{mediaId}/content（chat）。"""
        return cast(int, self._client._request(
            "GET", f"/api/messaging/media/files/{_segment(media_id)}/content",
            query={"messageId": message_id},
            accept="application/octet-stream",
            transfer=_Transfer(stream, progress, cancelled),
        ))

    def upload_file(self, operation_id: str, *, name: str, data: bytes) -> models.ChatFileItem:
        """上传聊天文件。PUT /api/messaging/media/files/{operationId}（chat）。"""
        return cast(models.ChatFileItem, self._client._request(
            "PUT", f"/api/messaging/media/files/{_segment(operation_id)}",
            query={"name": name},
            body=data,
            content_type="application/octet-stream",
        ))

    def upload_file_stream(
        self,
        operation_id: str,
        *,
        name: str,
        stream: BinaryIO,
        progress: Callable[[int], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> models.ChatFileItem:
        """上传聊天文件。PUT /api/messaging/media/files/{operationId}（chat）。"""
        return cast(models.ChatFileItem, self._client._request(
            "PUT", f"/api/messaging/media/files/{_segment(operation_id)}",
            query={"name": name},
            content_type="application/octet-stream",
            transfer=_Transfer(stream, progress, cancelled),
        ))

    def get_quota(self) -> models.ChatMediaQuota:
        """查询今日上传额度。GET /api/messaging/media/quota（chat）。"""
        return cast(models.ChatMediaQuota, self._client._request(
            "GET", "/api/messaging/media/quota",
        ))

    def list_stickers(self) -> list[models.ChatMediaItem]:
        """读取本人收藏表情。GET /api/messaging/media/stickers（chat）。"""
        return cast(list[models.ChatMediaItem], self._client._request(
            "GET", "/api/messaging/media/stickers",
            array=True,
        ))

    def set_sticker(
        self,
        media_id: str,
        *,
        enabled: bool,
        message_id: str | None | _Unset = _Unset.OMIT,
        upload_operation_id: str | None | _Unset = _Unset.OMIT,
    ) -> None:
        """设置收藏表情。PUT /api/messaging/media/stickers/{mediaId}（chat）。"""
        payload: models.ChangeChatSticker = {"enabled": enabled}
        if message_id is not _Unset.OMIT:
            payload["messageId"] = message_id
        if upload_operation_id is not _Unset.OMIT:
            payload["uploadOperationId"] = upload_operation_id
        self._client._request(
            "PUT", f"/api/messaging/media/stickers/{_segment(media_id)}",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def upload_image(
        self,
        operation_id: str,
        *,
        data: bytes,
        content_type: Literal['image/png', 'image/webp', 'image/jpeg', 'image/gif'],
    ) -> models.ChatMediaItem:
        """上传聊天图片。PUT /api/messaging/media/uploads/{operationId}（chat）。"""
        if content_type not in ('image/png', 'image/webp', 'image/jpeg', 'image/gif'):
            raise ValueError("不支持的上传格式")
        return cast(models.ChatMediaItem, self._client._request(
            "PUT", f"/api/messaging/media/uploads/{_segment(operation_id)}",
            body=data,
            content_type=content_type,
        ))

    def upload_image_stream(
        self,
        operation_id: str,
        *,
        content_type: Literal['image/png', 'image/webp', 'image/jpeg', 'image/gif'],
        stream: BinaryIO,
        progress: Callable[[int], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> models.ChatMediaItem:
        """上传聊天图片。PUT /api/messaging/media/uploads/{operationId}（chat）。"""
        if content_type not in ('image/png', 'image/webp', 'image/jpeg', 'image/gif'):
            raise ValueError("不支持的上传格式")
        return cast(models.ChatMediaItem, self._client._request(
            "PUT", f"/api/messaging/media/uploads/{_segment(operation_id)}",
            content_type=content_type,
            transfer=_Transfer(stream, progress, cancelled, image_upload=True),
        ))

    def get_image_access(
        self,
        media_id: str,
        *,
        variant: str,
        message_id: str | None = None,
        cached: bool | None = None,
    ) -> models.ChatMediaAccess:
        """取得短期图片地址。GET /api/messaging/media/{mediaId}/access（chat）。"""
        return cast(models.ChatMediaAccess, self._client._request(
            "GET", f"/api/messaging/media/{_segment(media_id)}/access",
            query={"variant": variant, "messageId": message_id, "cached": cached},
        ))

    def download_image(self, media_id: str, *, variant: str, message_id: str | None = None) -> bytes:
        """读取站内聊天图片。GET /api/messaging/media/{mediaId}/content（chat）。"""
        return cast(bytes, self._client._request(
            "GET", f"/api/messaging/media/{_segment(media_id)}/content",
            query={"variant": variant, "messageId": message_id},
            accept="image/webp",
        ))

    def download_image_to(
        self,
        media_id: str,
        *,
        variant: str,
        message_id: str | None = None,
        stream: BinaryIO,
        progress: Callable[[int], None] | None = None,
        cancelled: Callable[[], bool] | None = None,
    ) -> int:
        """读取站内聊天图片。GET /api/messaging/media/{mediaId}/content（chat）。"""
        return cast(int, self._client._request(
            "GET", f"/api/messaging/media/{_segment(media_id)}/content",
            query={"variant": variant, "messageId": message_id},
            accept="image/webp",
            transfer=_Transfer(stream, progress, cancelled),
        ))


class Messages(_Resource, _Cards):

    def send_card(
        self,
        conversation_id: str,
        *,
        kind: str,
        data: object,
        operation_id: str,
        reply_to_message_id: str | None | _Unset = _Unset.OMIT,
        note: str | None | _Unset = _Unset.OMIT,
        expected_joined_sequence: str | int | None | _Unset = _Unset.OMIT,
    ) -> None:
        """发送消息卡片。POST /api/messaging/conversations/{id}/cards（chat）。"""
        payload: models.SendCardBody = {"kind": kind, "data": data, "operationId": operation_id}
        if reply_to_message_id is not _Unset.OMIT:
            payload["replyToMessageId"] = reply_to_message_id
        if note is not _Unset.OMIT:
            payload["note"] = note
        if expected_joined_sequence is not _Unset.OMIT:
            payload["expectedJoinedSequence"] = expected_joined_sequence
        self._client._request(
            "POST", f"/api/messaging/conversations/{_segment(conversation_id)}/cards",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def deliver(
        self,
        conversation_id: str,
        *,
        card: models.SendCardBody | None | _Unset = _Unset.OMIT,
        forward: models.ForwardTextBody | None | _Unset = _Unset.OMIT,
    ) -> models.ChatReceipt:
        """发送单条媒体或转发文字并取得回执。POST /api/messaging/conversations/{id}/deliveries（chat）。"""
        payload: models.DeliverMessageRequest = {}
        if card is not _Unset.OMIT:
            payload["card"] = card
        if forward is not _Unset.OMIT:
            payload["forward"] = forward
        return cast(models.ChatReceipt, self._client._request(
            "POST", f"/api/messaging/conversations/{_segment(conversation_id)}/deliveries",
            body=payload,
            content_type="application/json",
        ))

    def forward_bundle(
        self,
        conversation_id: str,
        *,
        source_conversation_id: str,
        message_ids: list[str],
        operation_id: str,
        note: str | None | _Unset = _Unset.OMIT,
        expected_joined_sequence: str | int | None | _Unset = _Unset.OMIT,
    ) -> None:
        """合并转发聊天记录。POST /api/messaging/conversations/{id}/forward-bundles（chat）。"""
        payload: models.ForwardBundleBody = {"sourceConversationId": source_conversation_id, "messageIds": message_ids, "operationId": operation_id}
        if note is not _Unset.OMIT:
            payload["note"] = note
        if expected_joined_sequence is not _Unset.OMIT:
            payload["expectedJoinedSequence"] = expected_joined_sequence
        self._client._request(
            "POST", f"/api/messaging/conversations/{_segment(conversation_id)}/forward-bundles",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def forward(
        self,
        conversation_id: str,
        *,
        source_conversation_id: str,
        message_id: str,
        operation_id: str,
        note: str | None | _Unset = _Unset.OMIT,
        expected_joined_sequence: str | int | None | _Unset = _Unset.OMIT,
    ) -> None:
        """转发文字消息。POST /api/messaging/conversations/{id}/forwards（chat）。"""
        payload: models.ForwardTextBody = {"sourceConversationId": source_conversation_id, "messageId": message_id, "operationId": operation_id}
        if note is not _Unset.OMIT:
            payload["note"] = note
        if expected_joined_sequence is not _Unset.OMIT:
            payload["expectedJoinedSequence"] = expected_joined_sequence
        self._client._request(
            "POST", f"/api/messaging/conversations/{_segment(conversation_id)}/forwards",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def mark_mention_read(self, conversation_id: str, message_id: str) -> None:
        """标记一条提及已读。PUT /api/messaging/conversations/{id}/mentions/{messageId}/read（chat）。"""
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/mentions/{_segment(message_id)}/read",
            statuses=(204,),
        )

    def get_many(self, conversation_id: str, *, message_ids: Iterable[str]) -> list[models.MessageItem]:
        """刷新可见历史消息。GET /api/messaging/conversations/{id}/messages（chat）。"""
        return cast(list[models.MessageItem], self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/messages",
            query={"ids": _message_ids(message_ids)},
            array=True,
        ))

    def send(
        self,
        conversation_id: str,
        *,
        text: str,
        operation_id: str,
        reply_to_message_id: str | None | _Unset = _Unset.OMIT,
        expected_joined_sequence: str | int | None | _Unset = _Unset.OMIT,
    ) -> models.ChatReceipt:
        """发送聊天消息。POST /api/messaging/conversations/{id}/messages（chat）。"""
        payload: models.SendMessageBody = {"body": text, "operationId": operation_id}
        if reply_to_message_id is not _Unset.OMIT:
            payload["replyToMessageId"] = reply_to_message_id
        if expected_joined_sequence is not _Unset.OMIT:
            payload["expectedJoinedSequence"] = expected_joined_sequence
        return cast(models.ChatReceipt, self._client._request(
            "POST", f"/api/messaging/conversations/{_segment(conversation_id)}/messages",
            body=payload,
            content_type="application/json",
        ))

    def get(self, conversation_id: str, message_id: str) -> models.MessageItem:
        """读取一条可见消息。GET /api/messaging/conversations/{id}/messages/{messageId}（chat）。"""
        return cast(models.MessageItem, self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}",
        ))

    def get_context(self, conversation_id: str, message_id: str) -> models.ConversationDetail:
        """定位可见消息上下文。GET /api/messaging/conversations/{id}/messages/{messageId}/context（chat）。"""
        return cast(models.ConversationDetail, self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}/context",
        ))

    def set_reaction(self, conversation_id: str, message_id: str, *, emoji: str, enabled: bool) -> None:
        """设置气泡表情回应。PUT /api/messaging/conversations/{id}/messages/{messageId}/reaction（chat）。"""
        payload: models.SetReactionBody = {"emoji": emoji, "enabled": enabled}
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}/reaction",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def recall(self, conversation_id: str, message_id: str) -> models.MessageItem:
        """撤回自己的消息。PUT /api/messaging/conversations/{id}/messages/{messageId}/recall（chat）。"""
        return cast(models.MessageItem, self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}/recall",
        ))

    def get_red_packet_claims(self, conversation_id: str, message_id: str) -> list[models.RedPacketClaimItem]:
        """查看群红包领取明细。GET /api/messaging/conversations/{id}/messages/{messageId}/red-packet/claims（chat）。"""
        return cast(list[models.RedPacketClaimItem], self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}/red-packet/claims",
            array=True,
        ))

    def get_thread(self, conversation_id: str, message_id: str, *, after: str | int | None = None) -> models.ReplyThread:
        """只看这一串回复。GET /api/messaging/conversations/{id}/messages/{messageId}/thread（chat）。"""
        return cast(models.ReplyThread, self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}/thread",
            query={"after": after},
        ))

    def vote(self, conversation_id: str, message_id: str, *, option: str | int) -> None:
        """投票或更改选项。PUT /api/messaging/conversations/{id}/messages/{messageId}/vote（chat）。"""
        payload: models.PollVoteBody = {"option": option}
        self._client._request(
            "PUT", f"/api/messaging/conversations/{_segment(conversation_id)}/messages/{_segment(message_id)}/vote",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def get_recalls(self, conversation_id: str, *, after: str | int | None = None) -> list[models.MessageRecall]:
        """同步会话撤回标记。GET /api/messaging/conversations/{id}/recalls（chat）。"""
        return cast(list[models.MessageRecall], self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/recalls",
            query={"after": after},
            array=True,
        ))

    def get_timeline(
        self,
        conversation_id: str,
        *,
        before: str | int | None = None,
        after: str | int | None = None,
        take: str | int | None = None,
    ) -> models.ConversationTimeline:
        """分页读取会话消息。GET /api/messaging/conversations/{id}/timeline（chat）。"""
        return cast(models.ConversationTimeline, self._client._request(
            "GET", f"/api/messaging/conversations/{_segment(conversation_id)}/timeline",
            query={"before": before, "after": after, "take": take},
        ))

    def report(self, message_id: str, *, reason: str) -> None:
        """举报可见聊天消息。POST /api/messaging/messages/{id}/reports（chat）。"""
        payload: models.ReportMessageBody = {"reason": reason}
        self._client._request(
            "POST", f"/api/messaging/messages/{_segment(message_id)}/reports",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )


class Notifications(_Resource):

    def set_wallet_delivery(self, *, delivery: str) -> None:
        """设置钱包收支通知。PUT /api/messaging/notifications/channels/wallet/delivery（notice）。"""
        payload: models.NotificationChannelDeliveryBody = {"delivery": delivery}
        self._client._request(
            "PUT", "/api/messaging/notifications/channels/wallet/delivery",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def set_wallet_threshold(self, *, threshold: int) -> None:
        """设置钱包单笔提醒门槛。PUT /api/messaging/notifications/channels/wallet/threshold（notice）。"""
        payload: models.NotificationChannelThresholdBody = {"threshold": threshold}
        self._client._request(
            "PUT", "/api/messaging/notifications/channels/wallet/threshold",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def set_muted(self, channel: str, *, muted: bool) -> None:
        """设置本人通知频道的免打扰状态。PUT /api/messaging/notifications/channels/{channel}/muted（notice）。"""
        payload: models.NotificationChannelMuteBody = {"muted": muted}
        self._client._request(
            "PUT", f"/api/messaging/notifications/channels/{_segment(channel)}/muted",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def mark_channel_read(self, channel: str, *, through_id: str) -> None:
        """标记本频道截至指定通知的记录已读。PUT /api/messaging/notifications/channels/{channel}/read（notice）。"""
        payload: models.NotificationChannelReadBody = {"throughId": through_id}
        self._client._request(
            "PUT", f"/api/messaging/notifications/channels/{_segment(channel)}/read",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def set_topic(self, channel: str, topic: str, *, enabled: bool) -> None:
        """单独设置本人在一个频道的提醒项。PUT /api/messaging/notifications/channels/{channel}/topics/{topic}（notice）。"""
        payload: models.NotificationTopicBody = {"enabled": enabled}
        self._client._request(
            "PUT", f"/api/messaging/notifications/channels/{_segment(channel)}/topics/{_segment(topic)}",
            body=payload,
            content_type="application/json",
            statuses=(204,),
        )

    def mark_all_read(self) -> None:
        """标记自己的全部通知已读。PUT /api/messaging/notifications/read（notice）。"""
        self._client._request(
            "PUT", "/api/messaging/notifications/read",
            statuses=(204,),
        )

    def mark_read(self, notification_id: str) -> None:
        """标记一条通知已读。PUT /api/messaging/notifications/{id}/read（notice）。"""
        self._client._request(
            "PUT", f"/api/messaging/notifications/{_segment(notification_id)}/read",
            statuses=(204,),
        )

    def list(
        self,
        *,
        page: str | int | None = None,
        unread_only: bool | None = None,
        channel: str | None = None,
    ) -> list[models.NotificationItem]:
        """分页读取自己的通知。GET /api/messaging/notifications（notice）。"""
        return cast(list[models.NotificationItem], self._client._request(
            "GET", "/api/messaging/notifications",
            query={"page": page, "unreadOnly": unread_only, "channel": channel},
            array=True,
        ))


class Profile(_Resource):

    def get(self) -> models.UserProfileView:
        """读取自己的个人主页。GET /api/profiles/me（profile）。"""
        return cast(models.UserProfileView, self._client._request(
            "GET", "/api/profiles/me",
        ))


class Scratch(_Resource):

    def get(self) -> models.ScratchOverview:
        """读取果果乐首页。GET /api/scratch（scratch）。"""
        return cast(models.ScratchOverview, self._client._request(
            "GET", "/api/scratch",
        ))

    def list_games(self) -> list[models.ScratchGameDefinition]:
        """读取果果乐玩法和概率。GET /api/scratch/games（scratch）。"""
        return cast(list[models.ScratchGameDefinition], self._client._request(
            "GET", "/api/scratch/games",
            array=True,
        ))

    def list_tickets(
        self,
        *,
        game_type: Literal[0, 1, 2, 3, 4, 5, None] = None,
        page: str | int | None = None,
    ) -> models.ScratchTicketPage:
        """分页读取自己的果果乐记录。GET /api/scratch/tickets（scratch）。"""
        return cast(models.ScratchTicketPage, self._client._request(
            "GET", "/api/scratch/tickets",
            query={"gameType": game_type, "page": page},
        ))

    def buy_ticket(self, *, game_type: Literal[0, 1, 2, 3, 4, 5], operation_id: str) -> models.ScratchPurchaseResult:
        """购买果果乐。POST /api/scratch/tickets（scratch）。"""
        payload: models.ScratchGameplayPurchaseRequest = {"gameType": game_type, "operationId": operation_id}
        return cast(models.ScratchPurchaseResult, self._client._request(
            "POST", "/api/scratch/tickets",
            body=payload,
            content_type="application/json",
        ))

    def get_ticket(self, ticket_id: str) -> models.ScratchTicketItem:
        """读取自己的单张果果乐。GET /api/scratch/tickets/{id}（scratch）。"""
        return cast(models.ScratchTicketItem, self._client._request(
            "GET", f"/api/scratch/tickets/{_segment(ticket_id)}",
        ))

    def reveal_ticket(self, ticket_id: str) -> models.ScratchRevealResult:
        """揭晓并结算自己的果果乐。POST /api/scratch/tickets/{id}/reveal（scratch）。"""
        return cast(models.ScratchRevealResult, self._client._request(
            "POST", f"/api/scratch/tickets/{_segment(ticket_id)}/reveal",
        ))


class Skins(_Resource):

    def get_bubbles(self) -> models.ChatBubbleWardrobe:
        """读取自己的聊天气泡。GET /api/messaging/bubble-skins（shop）。"""
        return cast(models.ChatBubbleWardrobe, self._client._request(
            "GET", "/api/messaging/bubble-skins",
        ))

    def equip_bubble(self, *, key: str) -> models.ChatBubbleWardrobe:
        """切换自己的聊天气泡。PUT /api/messaging/bubble-skins/equipped（shop）。"""
        payload: models.EquipChatBubbleSkin = {"key": key}
        return cast(models.ChatBubbleWardrobe, self._client._request(
            "PUT", "/api/messaging/bubble-skins/equipped",
            body=payload,
            content_type="application/json",
        ))

    def get_shop(self) -> models.SkinShopView:
        """读取皮肤商城与回礼库存。GET /api/messaging/skin-shop（shop）。"""
        return cast(models.SkinShopView, self._client._request(
            "GET", "/api/messaging/skin-shop",
        ))

    def checkout(
        self,
        *,
        operation_id: str,
        kind: str,
        count: str | int | _Unset = _Unset.OMIT,
        skin: str | None | _Unset = _Unset.OMIT,
        pool: str | _Unset = _Unset.OMIT,
        choose_gifts: bool | None | _Unset = _Unset.OMIT,
        expected: models.SkinShopViewPendingDrawExpected | None | _Unset = _Unset.OMIT,
    ) -> models.SkinShopReceipt:
        """购买皮肤或结算典藏抽卡。POST /api/messaging/skin-shop/checkout（shop）。"""
        payload: models.SkinShopOrder = {"operationId": operation_id, "kind": kind}
        if count is not _Unset.OMIT:
            payload["count"] = count
        if skin is not _Unset.OMIT:
            payload["skin"] = skin
        if pool is not _Unset.OMIT:
            payload["pool"] = pool
        if choose_gifts is not _Unset.OMIT:
            payload["chooseGifts"] = choose_gifts
        if expected is not _Unset.OMIT:
            payload["expected"] = expected
        return cast(models.SkinShopReceipt, self._client._request(
            "POST", "/api/messaging/skin-shop/checkout",
            body=payload,
            content_type="application/json",
        ))

    def settle_gifts(self, *, operation_id: str, draw_operation_id: str, exchange: list[str | int]) -> models.SkinGiftReceipt:
        """确认本次抽卡的回礼。POST /api/messaging/skin-shop/gifts（shop）。"""
        payload: models.SkinGiftOrder = {"operationId": operation_id, "drawOperationId": draw_operation_id, "exchange": exchange}
        return cast(models.SkinGiftReceipt, self._client._request(
            "POST", "/api/messaging/skin-shop/gifts",
            body=payload,
            content_type="application/json",
        ))

    def get_history(self, *, page: str | int | None = None) -> models.SkinDrawHistory:
        """查询自己的抽卡历史。GET /api/messaging/skin-shop/history（shop）。"""
        return cast(models.SkinDrawHistory, self._client._request(
            "GET", "/api/messaging/skin-shop/history",
            query={"page": page},
        ))

    def redeem(self, *, operation_id: str, skin: str) -> models.SkinShopReceipt:
        """用碎屑或印章兑换装扮。POST /api/messaging/skin-shop/redeem（shop）。"""
        payload: models.SkinRedemption = {"operationId": operation_id, "skin": skin}
        return cast(models.SkinShopReceipt, self._client._request(
            "POST", "/api/messaging/skin-shop/redeem",
            body=payload,
            content_type="application/json",
        ))


class Wallet(_Resource):

    def read_balance(self) -> models.FruitBalance:
        """查询自己的果果余额。GET /api/fruit/balance（fruit）。"""
        return cast(models.FruitBalance, self._client._request(
            "GET", "/api/fruit/balance",
        ))

    def cultivate(self) -> models.DailyCultivationResult:
        """完成今日耕种。POST /api/fruit/cultivation（fruit）。"""
        return cast(models.DailyCultivationResult, self._client._request(
            "POST", "/api/fruit/cultivation",
        ))

    def get_statement(
        self,
        *,
        start: str,
        end: str,
        direction: str | None = None,
        after: str | None = None,
        snapshot: str | None = None,
        take: str | int | None = None,
    ) -> models.FruitStatement:
        """按日期和收支查询自己的账单。GET /api/fruit/statement（fruit）。"""
        return cast(models.FruitStatement, self._client._request(
            "GET", "/api/fruit/statement",
            query={"start": start, "end": end, "direction": direction, "after": after, "snapshot": snapshot, "take": take},
        ))

    def iter_statement(self, *, start: str, end: str,
                       direction: str | None = None) -> Iterator[models.FruitStatementItem]:
        """按需读取账单，保持第一页的快照和原有查询条件。"""
        for items in _statement_pages(self.get_statement, start, end, direction):
            yield from items

    def get(self, *, include_transactions: bool | None = None) -> models.FruitWallet:
        """读取自己的果实账户首页。GET /api/fruit/wallet（fruit）。"""
        return cast(models.FruitWallet, self._client._request(
            "GET", "/api/fruit/wallet",
            query={"includeTransactions": include_transactions},
        ))

    def get_balance(self) -> int | Decimal:
        """只查果果余额，省略近期流水。"""
        return _fruit(self.get(include_transactions=False).get("balance"), "余额")


class HolaClient(_Transport):
    """使用个人 API 令牌调用 Hola。通过 wallet、collections、messages 等资源访问接口。"""

    @cached_property
    def badges(self) -> Badges:
        return Badges(self)

    @cached_property
    def bistro(self) -> Bistro:
        return Bistro(self)

    @cached_property
    def checkin(self) -> CheckIn:
        return CheckIn(self)

    @cached_property
    def collections(self) -> Collections:
        return Collections(self)

    @cached_property
    def conversations(self) -> Conversations:
        return Conversations(self)

    @cached_property
    def drawing(self) -> Drawing:
        return Drawing(self)

    @cached_property
    def farm(self) -> Farm:
        return Farm(self)

    @cached_property
    def fishing(self) -> Fishing:
        return Fishing(self)

    @cached_property
    def groups(self) -> Groups:
        return Groups(self)

    @cached_property
    def leaderboards(self) -> Leaderboards:
        return Leaderboards(self)

    @cached_property
    def media(self) -> Media:
        return Media(self)

    @cached_property
    def messages(self) -> Messages:
        return Messages(self)

    @cached_property
    def notifications(self) -> Notifications:
        return Notifications(self)

    @cached_property
    def profile(self) -> Profile:
        return Profile(self)

    @cached_property
    def scratch(self) -> Scratch:
        return Scratch(self)

    @cached_property
    def skins(self) -> Skins:
        return Skins(self)

    @cached_property
    def wallet(self) -> Wallet:
        return Wallet(self)
