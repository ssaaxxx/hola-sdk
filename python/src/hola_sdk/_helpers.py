"""Small conversions for resource methods. No HTTP requests or retries here."""

from decimal import Decimal
import re
from collections.abc import Iterable
from enum import Enum

from ._transport import HolaTransportError


class _Unset(Enum):
    """Omission is different from sending a nullable field as JSON null."""

    OMIT = 0


def _integer(value: object, label: str) -> int:
    # Missing or malformed values must never look like a valid zero.
    if isinstance(value, str) and re.fullmatch(r"-?(?:0|[1-9][0-9]{0,18})", value):
        value = int(value)
    if type(value) is int and -(2**63) <= value < 2**63:
        return value
    raise HolaTransportError(f"响应缺少有效的{label}")


def _is_price(value: object) -> bool:
    if type(value) is int:
        return 1 <= value <= 1_000_000
    return (isinstance(value, Decimal) and value.is_finite() and Decimal("0.01") <= value <= 1_000_000
            and value.as_tuple().exponent >= -2)


def _fruit(value: object, label: str) -> int | Decimal:
    if isinstance(value, str) and re.fullmatch(r"-?(?:0|[1-9][0-9]{0,18})(?:\.[0-9]{1,2})?", value):
        value = Decimal(value) if "." in value else int(value)
    if (isinstance(value, Decimal) and value.is_finite() and value.as_tuple().exponent >= -2
            and -(2**63) <= value < 2**63):
        return int(value) if value == int(value) else value
    return _integer(value, label)


def _message_ids(values: Iterable[str]) -> str:
    if isinstance(values, (str, bytes)):
        raise TypeError("请传入消息 ID 列表")
    ids: list[str] = []
    for value in values:
        if len(ids) == 40:
            raise ValueError("一次最多读取 40 条消息")
        if not isinstance(value, str) or not value or "," in value or any(c.isspace() for c in value):
            raise ValueError("消息 ID 不能为空或包含逗号、空白字符")
        ids.append(value)
    if not ids:
        raise ValueError("至少传入一个消息 ID")
    return ",".join(ids)
