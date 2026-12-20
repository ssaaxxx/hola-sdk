"""Decode message cards locally. Unknown versions keep their original payload."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

from . import models
from ._cards import _id
from ._helpers import _integer
from ._transport import HolaTransportError


@dataclass(frozen=True, slots=True)
class TextContent:
    text: str


@dataclass(frozen=True, slots=True)
class MediaContent:
    media_id: str
    width: int
    height: int
    expires_at: str | None


@dataclass(frozen=True, slots=True)
class ImageContent(MediaContent):
    caption: str | None = None


@dataclass(frozen=True, slots=True)
class StickerContent(MediaContent):
    pass


@dataclass(frozen=True, slots=True)
class RichImageContent:
    parts: tuple[TextContent | ImageContent, ...]


@dataclass(frozen=True, slots=True)
class FileContent:
    media_id: str
    file_name: str
    bytes: int
    expires_at: str | None


@dataclass(frozen=True, slots=True)
class PollOption:
    text: str
    votes: int


@dataclass(frozen=True, slots=True)
class PollContent:
    question: str
    options: tuple[PollOption, ...]
    closes_utc: str
    my_option: int | None


@dataclass(frozen=True, slots=True)
class PatContent:
    target_user_id: str
    target_name: str
    suffix: str | None
    effect: str | None


@dataclass(frozen=True, slots=True)
class UnknownContent:
    kind: str
    version: str | int
    data: object


MessageContent: TypeAlias = (
    TextContent | ImageContent | StickerContent | RichImageContent | FileContent | PollContent | PatContent | UnknownContent
)


def _str(value: object) -> str:
    if not isinstance(value, str):
        raise ValueError("卡片文字缺失")
    return value


def _optional(value: object) -> str | None:
    return None if value is None else _str(value)


def _media_fields(data: dict[str, object]) -> tuple[str, int, int, str | None]:
    return (_id(_str(data["mediaId"])), _integer(data["width"], "图片宽度"), _integer(data["height"], "图片高度"),
            _optional(data.get("expiresAt")))


def _image(data: dict[str, object]) -> ImageContent:
    return ImageContent(*_media_fields(data), _optional(data.get("caption")))


def parse_content(item: models.MessageItem) -> MessageContent:
    """将 messages.get 等返回的消息解码成内容对象，无需联网。"""
    card = item.get("card")
    if card is None:
        return TextContent(item["body"])
    kind, version, data = card.get("kind", ""), card.get("version", 0), card.get("data")
    if isinstance(data, dict) and type(version) in (int, str):
        try:
            if version in (1, "1"):
                if kind == "image":
                    return _image(data)
                if kind == "sticker":
                    return StickerContent(*_media_fields(data))
                if kind == "file":
                    return FileContent(_id(_str(data["mediaId"])), _str(data["fileName"]),
                                       _integer(data["bytes"], "文件大小"), _optional(data.get("expiresAt")))
                if kind == "group.poll":
                    options = tuple(PollOption(_str(o["text"]), _integer(o["votes"], "票数")) for o in data["options"])
                    mine = data.get("myOption")
                    return PollContent(_str(data["question"]), options, _str(data["closesUtc"]),
                                       None if mine is None else _integer(mine, "选项"))
                if kind == "group.pat":
                    return PatContent(_str(data["targetUserId"]), _str(data["targetName"]),
                                      _optional(data.get("suffix")), _optional(data.get("effect")))
            if version in (2, "2") and kind == "image" and isinstance(data.get("parts"), list):
                parts = tuple(TextContent(_str(part["text"])) if "text" in part and "mediaId" not in part else _image(part)
                              for part in data["parts"])
                if any(isinstance(part, ImageContent) for part in parts):
                    return RichImageContent(parts)
        except (KeyError, ValueError, TypeError, HolaTransportError):
            # Keep the rest of a page readable even when one card is incomplete.
            pass
    return UnknownContent(kind, version, data)
