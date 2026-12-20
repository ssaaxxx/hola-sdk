"""Typed helpers for chat cards. Uploads and sends are independently idempotent."""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from itertools import islice
from os import PathLike
from pathlib import Path
from typing import TYPE_CHECKING, Literal, TypeVar

from . import models
from ._helpers import _Unset
from ._transport import HolaCancelledError, HolaTransportError, _segment

if TYPE_CHECKING:
    from .client import HolaClient

_IMAGE_TYPES: dict[str, Literal["image/png", "image/jpeg", "image/gif", "image/webp"]] = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp",
}
_TEXT_LIMIT = 2000
_IMAGE_LIMIT = 9
_Receipt = TypeVar("_Receipt", models.ChatMediaItem, models.ChatFileItem)


def _id(value: str) -> str:
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{32}", value) or value == "0" * 32:
        raise ValueError("操作编号、媒体 ID 和来源消息 ID 须为非全零的 32 位小写十六进制")
    return value


def _length(text: str) -> int:
    return len(text.encode("utf-16-le")) // 2


def _caption(text: str | None) -> None:
    if text is not None and ("\0" in text or not 1 <= _length(text.strip()) <= _TEXT_LIMIT):
        raise ValueError("图片配文须为 1～2000 个 UTF-16 代码单元，无配文请省略")


def _target(conversation: str, operation: str, reply: str | None, joined: str | int | None) -> int | None:
    # Fail before charging the caller's upload quota for a malformed command.
    _segment(conversation)
    _id(operation)
    if not conversation.strip() or reply is not None and (not reply.strip() or "\0" in reply):
        raise ValueError("会话与引用消息 ID 不能为空")
    if isinstance(joined, str) and re.fullmatch("[1-9][0-9]{0,18}", joined):
        joined = int(joined)
    if joined is not None and (type(joined) is not int or not 0 < joined < 2**63):
        raise ValueError("请提供确认发送时的正整数入群序号")
    return joined


def _uploaded(receipt: _Receipt, on_uploaded: Callable[[_Receipt], None] | None,
              cancelled: Callable[[], bool] | None) -> str:
    try:
        media_id = _id(receipt["mediaId"])
    except (KeyError, TypeError, ValueError) as exc:
        raise HolaTransportError("上传回执缺少有效媒体 ID，请先核对原上传") from exc
    if on_uploaded is not None:
        on_uploaded(receipt.copy())
    if cancelled is not None and cancelled():
        raise HolaCancelledError("上传完成，已取消后续发送，请保留原上传编号")
    return media_id


def _upload_image(client: HolaClient, file: str | PathLike[str], upload_id: str,
                  progress: Callable[[int], None] | None, cancelled: Callable[[], bool] | None) -> models.ChatMediaItem:
    path = Path(file)
    mime = _IMAGE_TYPES.get(path.suffix.lower())
    if mime is None:
        raise ValueError("请选择 PNG、JPEG、GIF 或 WebP 图片")
    with path.open("rb") as stream:
        return client.media.upload_image_stream(
            upload_id, stream=stream, content_type=mime, progress=progress, cancelled=cancelled)


def _upload_file(client: HolaClient, file: str | PathLike[str], upload_id: str,
                  progress: Callable[[int], None] | None, cancelled: Callable[[], bool] | None) -> models.ChatFileItem:
    path = Path(file)
    with path.open("rb") as stream:
        return client.media.upload_file_stream(
            upload_id, name=path.name, stream=stream, progress=progress, cancelled=cancelled)


def _image_data(media_id: str, caption: str | None) -> dict[str, str]:
    data = {"mediaId": _id(media_id)}
    if caption is not None:
        data["caption"] = caption
    return data


def _file_data(media_id: str, upload_operation_id: str) -> dict[str, str]:
    return {"mediaId": _id(media_id), "uploadOperationId": _id(upload_operation_id)}


def _forward_data(source_message_id: str, media_id: str | None) -> dict[str, str]:
    data = {"sourceMessageId": _id(source_message_id)}
    if media_id is not None:
        data["mediaId"] = _id(media_id)
    return data


class _Cards:
    if TYPE_CHECKING:
        _client: HolaClient

    def _card(self, conversation: str, operation: str, reply: str | None, joined: str | int | None,
              kind: str, data: object) -> None:
        joined = _target(conversation, operation, reply, joined)
        self._client.messages.send_card(
            conversation, operation_id=operation, kind=kind, data=data,
            reply_to_message_id=reply if reply is not None else _Unset.OMIT,
            expected_joined_sequence=joined if joined is not None else _Unset.OMIT,
        )

    def send_image(
        self, conversation_id: str, *, file: str | PathLike[str], operation_id: str,
        caption: str | None = None, upload_operation_id: str | None = None,
        on_uploaded: Callable[[models.ChatMediaItem], None] | None = None,
        progress: Callable[[int], None] | None = None, cancelled: Callable[[], bool] | None = None,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> models.ChatMediaItem:
        """上传本地图片后发送。可用 on_uploaded 保存回执，发送失败时用 send_uploaded_image 续发。"""
        _target(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence)
        _caption(caption)
        upload_id = operation_id if upload_operation_id is None else _id(upload_operation_id)
        item = _upload_image(self._client, file, upload_id, progress, cancelled)
        media_id = _uploaded(item, on_uploaded, cancelled)
        self.send_uploaded_image(
            conversation_id, media_id=media_id, operation_id=operation_id, caption=caption,
            reply_to_message_id=reply_to_message_id, expected_joined_sequence=expected_joined_sequence)
        return item

    def send_file(
        self, conversation_id: str, *, file: str | PathLike[str], operation_id: str,
        upload_operation_id: str | None = None, on_uploaded: Callable[[models.ChatFileItem], None] | None = None,
        progress: Callable[[int], None] | None = None, cancelled: Callable[[], bool] | None = None,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> models.ChatFileItem:
        """上传本地文件后发送。仅上传文件名，默认将发送编号同时用作独立上传范围内的编号。"""
        _target(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence)
        upload_id = operation_id if upload_operation_id is None else _id(upload_operation_id)
        item = _upload_file(self._client, file, upload_id, progress, cancelled)
        media_id = _uploaded(item, on_uploaded, cancelled)
        self.send_uploaded_file(
            conversation_id, media_id=media_id, upload_operation_id=upload_id,
            operation_id=operation_id, reply_to_message_id=reply_to_message_id,
            expected_joined_sequence=expected_joined_sequence)
        return item

    def send_uploaded_image(
        self, conversation_id: str, *, media_id: str, operation_id: str, caption: str | None = None,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> None:
        """从本人有效上传回执发送单图，配文与图片属于同一条消息。"""
        _caption(caption)
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "image",
                   _image_data(media_id, caption))

    def send_uploaded_file(
        self, conversation_id: str, *, media_id: str, upload_operation_id: str, operation_id: str,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> None:
        """按媒体 ID 和原上传编号发送文件，无需重传。"""
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "file",
                   _file_data(media_id, upload_operation_id))

    def send_sticker(
        self, conversation_id: str, *, media_id: str, operation_id: str,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> None:
        """发送本人收藏的表情。"""
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "sticker",
                   {"mediaId": _id(media_id)})

    def send_poll(
        self, conversation_id: str, *, question: str, options: Iterable[str], operation_id: str,
        hours: Literal[1, 24, 72] = 24, reply_to_message_id: str | None = None,
        expected_joined_sequence: str | int | None = None,
    ) -> None:
        """在群聊中发起有 2～8 个选项的单选投票。"""
        if isinstance(options, (str, bytes)):
            raise TypeError("请传入投票选项列表")
        choices = list(islice(options, 9))
        if (type(hours) is not int or hours not in (1, 24, 72) or not 1 <= _length(question.strip()) <= 100
                or not 2 <= len(choices) <= 8 or any(not 1 <= _length(x.strip()) <= 60 for x in choices)):
            raise ValueError("请提供有效的问题、2～8 个选项和 1、24 或 72 小时的时长")
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "group.poll",
                   {"question": question, "options": choices, "hours": hours})

    def send_rich_image(
        self, conversation_id: str, *, parts: Iterable[str | models.ChatMediaItem], operation_id: str,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> None:
        """按顺序传入文字和 1～9 份图片上传回执。相邻文字自动合并，保留空白和重复图片。"""
        if isinstance(parts, (str, bytes, dict)):
            raise TypeError("请按顺序传入文字和图片上传回执")
        segments: list[dict[str, str]] = []
        images = units = 0
        for part in parts:
            if isinstance(part, str):
                units += _length(part)
                if not part or units > _TEXT_LIMIT:
                    raise ValueError("文字段不能为空，总长最多 2000 个 UTF-16 代码单元")
                if segments and "text" in segments[-1]:
                    segments[-1]["text"] += part
                else:
                    segments.append({"text": part})
            else:
                images += 1
                if images > _IMAGE_LIMIT or not isinstance(part, dict) or "mediaId" not in part:
                    raise ValueError("请提供 1～9 份图片上传回执")
                segments.append({"mediaId": _id(part["mediaId"])})
        if not images:
            raise ValueError("图文消息至少包含一张图片")
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "image",
                   {"parts": segments})

    def forward_image(
        self, conversation_id: str, *, source_message_id: str, operation_id: str, media_id: str | None = None,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> None:
        """转发指定图片或表情。仅转发整条图文消息时省略 media_id。"""
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "image",
                   _forward_data(source_message_id, media_id))

    def forward_file(
        self, conversation_id: str, *, source_message_id: str, operation_id: str, media_id: str,
        reply_to_message_id: str | None = None, expected_joined_sequence: str | int | None = None,
    ) -> None:
        """转发可见文件，复用原文件和到期时间。"""
        self._card(conversation_id, operation_id, reply_to_message_id, expected_joined_sequence, "file",
                   _forward_data(source_message_id, _id(media_id)))
