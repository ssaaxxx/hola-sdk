"""Conversation handles, recoverable text sends and lazy history."""

from __future__ import annotations

from asyncio import CancelledError
from collections.abc import AsyncIterator, Callable, Iterator
from dataclasses import dataclass, field
import json
from os import PathLike
from typing import TypeVar

from . import client as _api, models
from ._cards import (
    _TEXT_LIMIT, _caption, _file_data, _forward_data, _id, _image_data, _length, _target,
    _upload_file, _upload_image, _uploaded,
)
from ._content import FileContent, MediaContent, MessageContent, RichImageContent, TextContent, parse_content
from ._helpers import _Unset, _integer
from ._operations import _annotate, _async_rows, _async_write, _number, _writing
from ._transport import HolaTransportError
from ._workflows import _AsyncResource, _async_method, _run

_Media = TypeVar("_Media", models.ChatMediaItem, models.ChatFileItem)


@dataclass(frozen=True, slots=True)
class SentMessage:
    conversation_id: str
    operation_id: str
    message_id: str
    sequence: int
    raw: models.ChatReceipt = field(repr=False)
    media: models.ChatMediaItem | models.ChatFileItem | None = field(default=None, repr=False)
    upload_operation_id: str | None = None

    @classmethod
    def _load(cls, conversation_id: str, operation_id: str, raw: models.ChatReceipt,
              media: models.ChatMediaItem | models.ChatFileItem | None = None,
              upload_operation_id: str | None = None) -> SentMessage:
        sequence = _integer(raw.get("sequence"), "消息序号")
        mid = raw.get("messageId")
        if (raw.get("conversationId") != conversation_id or raw.get("operationId") != operation_id
                or sequence <= 0 or not isinstance(mid, str) or not mid.strip()):
            raise HolaTransportError("发送回执不完整或与请求不符，请核对原操作")
        return cls(conversation_id, operation_id, mid, sequence, raw, media, upload_operation_id)


def _check_text(text: str) -> None:
    if (not isinstance(text, str) or "\0" in text or not 1 <= _length(text.strip()) <= _TEXT_LIMIT):
        raise ValueError("消息须为 1～2000 个 UTF-16 代码单元")


def _send_text(client: _api.HolaClient, conversation_id: str, op: str, text: str,
               reply: str | None = None, expected: int | None = None) -> SentMessage:
    raw = client.messages.send(conversation_id, text=text, operation_id=op,
                               reply_to_message_id=reply or _Unset.OMIT,
                               expected_joined_sequence=expected or _Unset.OMIT)
    return SentMessage._load(conversation_id, op, raw)


@dataclass(frozen=True, slots=True)
class PreparedSend:
    chat: Chat
    text: str = field(repr=False)
    operation_id: str
    reply_to_message_id: str | None

    def __post_init__(self) -> None:
        _target(self.chat.id, self.operation_id, self.reply_to_message_id, self.chat._expected)
        _check_text(self.text)

    def export_json(self) -> str:
        """仅导出本站、会话范围和请求参数。含消息正文，请按账号安全保存。"""
        return json.dumps({
            "site": self.chat._client._root, "viewerId": self.chat.viewer_id, "conversationId": self.chat.id,
            "joinedSequence": self.chat.joined_sequence, "text": self.text,
            "operationId": self.operation_id, "replyToMessageId": self.reply_to_message_id,
        }, ensure_ascii=False, separators=(",", ":"))

    def submit(self) -> SentMessage:
        """按此操作编号提交一次，异常时保留原始请求。"""
        with _writing(self.operation_id):
            return _send_text(self.chat._client, self.chat.id, self.operation_id, self.text,
                              self.reply_to_message_id, self.chat._expected)


@dataclass(frozen=True, slots=True)
class User:
    id: str
    user_name: str
    name: str
    _client: _api.HolaClient = field(repr=False)

    def send(self, text: str, *, operation_id: str | None = None) -> SentMessage:
        """创建或复用与此用户的私聊，发送一条文字消息。"""
        _check_text(text)
        op = _id(_number(operation_id))
        with _writing(op):
            room = self._client.conversations.start_direct(other_id=self.id).get("conversationId")
            if not isinstance(room, str) or not room.strip():
                raise HolaTransportError("未取得私聊会话编号，消息未发送")
            return _send_text(self._client, room, op, text)


class Users:
    def __init__(self, client: _api.HolaClient):
        self._client = client

    def find(self, user_name: str) -> User:
        """按完整账号名精确查找用户，区分大小写。未找到时抛出 HTTP 404。"""
        if (not isinstance(user_name, str) or not user_name.strip() or "\0" in user_name
                or _length(user_name) > 100):
            raise ValueError("请提供完整账号名，最多 100 个 UTF-16 代码单元")
        row = self._client.conversations.find_user(user_name=user_name)
        user_id = row.get("id")
        name = row.get("name")
        if (row.get("userName") != user_name or not isinstance(user_id, str)
                or not user_id.strip() or not isinstance(name, str)):
            raise HolaTransportError("用户信息不完整或账号与查询不符")
        return User(user_id, user_name, name, self._client)


@dataclass(frozen=True, slots=True)
class Sender:
    id: str | None
    name: str
    avatar_key: str | None


@dataclass(frozen=True, slots=True)
class Message:
    chat: Chat
    id: str
    sequence: int
    text: str
    sender: Sender
    content: MessageContent
    raw: models.MessageItem = field(repr=False)

    @classmethod
    def _load(cls, chat: Chat, row: models.MessageItem) -> Message:
        try:
            if not isinstance(row.get("id"), str) or not row["id"].strip():
                raise HolaTransportError("消息缺少编号")
            sender = Sender(row["senderId"], row["senderName"], row.get("avatarKey"))
            return cls(chat, row["id"], _integer(row["sequence"], "消息序号"), row["body"],
                       sender, parse_content(row), row)
        except (AttributeError, KeyError, TypeError) as exc:
            raise HolaTransportError("聊天记录中的消息不完整，请重新查询") from exc

    def reply(self, text: str, *, operation_id: str | None = None) -> SentMessage:
        return self.chat.send(text, operation_id=operation_id, reply_to_message_id=self.id)

    def react(self, emoji: str, *, enabled: bool = True) -> None:
        self.chat._client.messages.set_reaction(self.chat.id, self.id, emoji=emoji, enabled=enabled)

    def recall(self) -> Message:
        item = self._load(self.chat, self.chat._client.messages.recall(self.chat.id, self.id))
        if item.id != self.id or item.sequence != self.sequence:
            raise HolaTransportError("撤回回执与原消息不符，请核对消息")
        return item

    def forward(self, target: Chat, *, operation_id: str | None = None) -> SentMessage:
        """转发整条消息并核对回执，不重新上传媒体。"""
        if target._client is not self.chat._client:
            raise ValueError("请使用同一客户端打开目标会话")
        if self.raw.get("recalledAt") is not None:
            raise ValueError("已撤回的消息无法转发")
        op = _id(_number(operation_id))
        with _writing(op):
            if isinstance(self.content, TextContent):
                request: models.ForwardTextBody = {
                    "sourceConversationId": self.chat.id, "messageId": self.id, "operationId": op,
                }
                if target._expected is not None:
                    request["expectedJoinedSequence"] = target._expected
                raw = target._client.messages.deliver(target.id, forward=request)
                return SentMessage._load(target.id, op, raw)
            if isinstance(self.content, (FileContent, MediaContent, RichImageContent)):
                kind = "file" if isinstance(self.content, FileContent) else "image"
                media_id = None if isinstance(self.content, RichImageContent) else self.content.media_id
                return target._card(op, kind, _forward_data(self.id, media_id))
            raise ValueError("此类消息不支持直接转发")


@dataclass(frozen=True, slots=True)
class Chat:
    id: str
    name: str
    viewer_id: str
    is_group: bool
    joined_sequence: int
    _client: _api.HolaClient = field(repr=False)

    @property
    def _expected(self) -> int | None:
        return self.joined_sequence if self.is_group else None

    def prepare_send(self, text: str, *, operation_id: str | None = None,
                     reply_to_message_id: str | None = None) -> PreparedSend:
        return PreparedSend(self, text, _number(operation_id), reply_to_message_id)

    def restore_send(self, payload: str) -> PreparedSend:
        """只接受原站点、原账号、原会话、原入群范围的已保存请求。"""
        data = json.loads(payload)
        if (not isinstance(data, dict) or data.get("site") != self._client._root
                or data.get("viewerId") != self.viewer_id
                or data.get("conversationId") != self.id or type(data.get("joinedSequence")) is not int
                or data["joinedSequence"] != self.joined_sequence
                or not isinstance(data.get("operationId"), str) or not isinstance(data.get("text"), str)
                or "replyToMessageId" not in data
                or data["replyToMessageId"] is not None and not isinstance(data["replyToMessageId"], str)):
            raise ValueError("请求不完整或会话范围已变更，请核对原请求")
        return PreparedSend(self, data["text"], data["operationId"], data["replyToMessageId"])

    def send(self, text: str, *, operation_id: str | None = None, reply_to_message_id: str | None = None) -> SentMessage:
        return self.prepare_send(text, operation_id=operation_id, reply_to_message_id=reply_to_message_id).submit()

    def _card(self, op: str, kind: str, data: dict[str, str], reply: str | None = None,
              media: models.ChatMediaItem | models.ChatFileItem | None = None,
              upload_operation_id: str | None = None) -> SentMessage:
        card: models.SendCardBody = {"kind": kind, "data": data, "operationId": op}
        if self._expected is not None:
            card["expectedJoinedSequence"] = self._expected
        if reply is not None:
            card["replyToMessageId"] = reply
        raw = self._client.messages.deliver(self.id, card=card)
        return SentMessage._load(self.id, op, raw, media, upload_operation_id)

    def _upload(self, kind: str, op: str, upload_id: str | None, reply: str | None,
                upload: Callable[[str], _Media], on_uploaded: Callable[[_Media], None] | None,
                cancelled: Callable[[], bool] | None, caption: str | None = None) -> SentMessage:
        _target(self.id, op, reply, self._expected)
        upload_id = op if upload_id is None else _id(upload_id)
        media_id: str | None = None

        def record(item: _Media) -> None:
            nonlocal media_id
            media_id = item["mediaId"]
            if on_uploaded is not None:
                on_uploaded(item)

        with _writing(op):
            try:
                item = upload(upload_id)
                key = _uploaded(item, record, cancelled)
                data = _image_data(key, caption) if kind == "image" else _file_data(key, upload_id)
                return self._card(op, kind, data, reply, item, upload_id)
            except (Exception, CancelledError) as error:
                _annotate(error, upload_operation_id=upload_id, media_id=media_id)
                raise

    def send_image(self, file: str | PathLike[str], *, caption: str | None = None, operation_id: str | None = None,
                   upload_operation_id: str | None = None, reply_to_message_id: str | None = None,
                   on_uploaded: Callable[[models.ChatMediaItem], None] | None = None,
                   progress: Callable[[int], None] | None = None, cancelled: Callable[[], bool] | None = None,
                   ) -> SentMessage:
        _caption(caption)
        return self._upload("image", _number(operation_id), upload_operation_id, reply_to_message_id,
                            lambda uid: _upload_image(self._client, file, uid, progress, cancelled),
                            on_uploaded, cancelled, caption)

    def send_file(self, file: str | PathLike[str], *, operation_id: str | None = None,
                  upload_operation_id: str | None = None, reply_to_message_id: str | None = None,
                  on_uploaded: Callable[[models.ChatFileItem], None] | None = None,
                  progress: Callable[[int], None] | None = None, cancelled: Callable[[], bool] | None = None,
                  ) -> SentMessage:
        return self._upload("file", _number(operation_id), upload_operation_id, reply_to_message_id,
                            lambda uid: _upload_file(self._client, file, uid, progress, cancelled),
                            on_uploaded, cancelled)

    def latest(self) -> Message | None:
        """读取最新一条可见消息。没有可见消息时返回 None。"""
        return next(self.history(limit=1), None)

    def history(self, *, limit: int = 50, after: int | None = None) -> Iterator[Message]:
        """从最新向前遍历。给定 after 则只按时间正序读取之后的消息。"""
        for page in self._pages(limit, after):
            yield from page

    def _pages(self, limit: int, after: int | None) -> Iterator[list[Message]]:
        if type(limit) is not int or limit < 0 or after is not None and (type(after) is not int or after < 0):
            raise ValueError("limit 和 after 须为非负整数")
        before: int | None = None
        while limit:
            take = min(160, limit)
            page = self._client.messages.get_timeline(self.id, before=before, after=after, take=take)
            if _integer(page.get("joinedSequence"), "入群序号") != self.joined_sequence:
                raise HolaTransportError("入群范围已变化，请重新打开会话")
            rows, more = page.get("messages"), page.get("hasMore")
            if not isinstance(rows, list) or len(rows) > take or type(more) is not bool or more and not rows:
                raise HolaTransportError("聊天记录分页不完整，请重新查询")
            batch: list[Message] = []
            last = after or 0
            for row in rows:
                item = Message._load(self, row)
                seq = item.sequence
                if seq < self.joined_sequence or seq <= last or before is not None and seq >= before:
                    raise HolaTransportError("聊天记录范围或顺序异常，请重新查询")
                batch.append(item)
                last = seq
            if after is None:
                batch.reverse()
            yield batch
            if not more:
                return
            limit -= len(batch)
            if after is not None:
                after = batch[-1].sequence
            else:
                before = batch[-1].sequence


class Chats:
    def __init__(self, client: _api.HolaClient):
        self._client = client

    def open(self, conversation_id: str) -> Chat:
        """读取并绑定当前会话，保留发送时需核对的入群范围。"""
        row = self._client.conversations.get_summary(conversation_id)
        if row.get("id") != conversation_id:
            raise HolaTransportError("会话编号与请求不符，请重新打开会话")
        return self._bind(row)

    def list(self, *, take: int = 50, skip: int = 0) -> list[Chat]:
        """用一次请求读取一页会话，不再逐个获取详情。"""
        if (type(take) is not int or not 1 <= take <= 200
                or type(skip) is not int or not 0 <= skip <= 2**31 - 1):
            raise ValueError("请指定 1～200 个会话及非负跳过数量")
        rows = self._client.conversations.list(take=take, skip=skip)
        chats = [self._bind(row) for row in rows]
        if (len(chats) > take or len({chat.id for chat in chats}) != len(chats)
                or len({chat.viewer_id for chat in chats}) > 1):
            raise HolaTransportError("会话列表与请求范围不符，请重新查询")
        return chats

    def _bind(self, raw: models.ConversationIdentity | models.ConversationSummary) -> Chat:
        if not isinstance(raw, dict):
            raise HolaTransportError("会话信息格式异常")
        conversation_id = raw.get("id")
        joined = _integer(raw.get("joinedSequence"), "入群序号")
        kind = raw.get("kind")
        viewer = raw.get("viewerId")
        name = raw.get("name")
        if (not isinstance(conversation_id, str) or not conversation_id.strip()
                or type(kind) is not int or kind not in (0, 1)
                or not isinstance(viewer, str) or not viewer.strip()
                or not isinstance(name, str) or joined < 1):
            raise HolaTransportError("会话信息不完整，请重新打开会话")
        return Chat(conversation_id, name, viewer, kind == 1, joined, self._client)


class AsyncUser(_AsyncResource[User]):
    def __init__(self, user: User):
        super().__init__(user)
        self.id, self.user_name, self.name = user.id, user.user_name, user.name

    send = _async_write(User.send)


class AsyncUsers(_AsyncResource[Users]):
    async def find(self, user_name: str) -> AsyncUser:
        return AsyncUser(await _run(self._sync.find, user_name))


class AsyncPreparedSend(_AsyncResource[PreparedSend]):
    @property
    def operation_id(self) -> str:
        return self._sync.operation_id

    def export_json(self) -> str:
        return self._sync.export_json()

    async def submit(self) -> SentMessage:
        with _writing(self.operation_id):
            return await _run(self._sync.submit)


class AsyncMessage(_AsyncResource[Message]):
    def __init__(self, item: Message, chat: AsyncChat):
        super().__init__(item)
        self.chat = chat
        self.id, self.sequence, self.text = item.id, item.sequence, item.text
        self.sender, self.content, self.raw = item.sender, item.content, item.raw

    reply = _async_write(Message.reply)
    react = _async_method(Message.react)

    async def recall(self) -> AsyncMessage:
        return AsyncMessage(await _run(self._sync.recall), self.chat)

    async def forward(self, target: AsyncChat, *, operation_id: str | None = None) -> SentMessage:
        op = _number(operation_id)
        with _writing(op):
            return await _run(self._sync.forward, target._sync, operation_id=op)


class AsyncChat(_AsyncResource[Chat]):
    def __init__(self, chat: Chat):
        super().__init__(chat)
        self.id, self.name, self.viewer_id = chat.id, chat.name, chat.viewer_id
        self.is_group, self.joined_sequence = chat.is_group, chat.joined_sequence

    def prepare_send(self, text: str, *, operation_id: str | None = None,
                     reply_to_message_id: str | None = None) -> AsyncPreparedSend:
        return AsyncPreparedSend(self._sync.prepare_send(
            text, operation_id=operation_id, reply_to_message_id=reply_to_message_id))

    def restore_send(self, payload: str) -> AsyncPreparedSend:
        return AsyncPreparedSend(self._sync.restore_send(payload))

    send = _async_write(Chat.send)
    send_image = _async_write(Chat.send_image, upload=True)
    send_file = _async_write(Chat.send_file, upload=True)

    async def latest(self) -> AsyncMessage | None:
        message = await _run(self._sync.latest)
        return AsyncMessage(message, self) if message is not None else None

    async def history(self, *, limit: int = 50, after: int | None = None) -> AsyncIterator[AsyncMessage]:
        async for item in _async_rows(self._sync._pages(limit, after)):
            yield AsyncMessage(item, self)


class AsyncChats(_AsyncResource[Chats]):
    async def open(self, conversation_id: str) -> AsyncChat:
        return AsyncChat(await _run(self._sync.open, conversation_id))

    async def list(self, *, take: int = 50, skip: int = 0) -> list[AsyncChat]:
        return [AsyncChat(chat) for chat in await _run(self._sync.list, take=take, skip=skip)]
