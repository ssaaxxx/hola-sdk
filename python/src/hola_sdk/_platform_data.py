"""App-scoped data. All requests use the same delegated session as the platform identity."""

from __future__ import annotations

from base64 import b64decode, b64encode
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re
from threading import Lock

from ._session import _KEY, _valid_id
from ._operations import _async_write, _number, _writing
from ._transport import HolaApiError, HolaTransportError, _Transport, _remaining
from ._workflows import _AsyncResource, _async_method

_MAX_BYTES = 1024 * 1024
_MAX_VALUE = 1_000_000_000
_MONTH = re.compile(r"(?!0000)[0-9]{4}-(?:0[1-9]|1[0-2])")
_CLOUD = "/api/platform/cloud"
_ACHIEVEMENTS = "/api/platform/achievements"
_BOARDS = "/api/platform/leaderboards/"


def _valid_key(key: object) -> bool:
    return isinstance(key, str) and _KEY.fullmatch(key) is not None


def _key(key: str) -> str:
    if not _valid_key(key):
        raise ValueError("标识须以小写字母开头，只含小写字母、数字、下划线或连字符，最多 48 位")
    return key


def _valid_int(value: object, low: int = 0, high: int = _MAX_VALUE) -> bool:
    return type(value) is int and low <= value <= high


def _operation(operation_id: str | None) -> str:
    value = _number(operation_id)
    if not _valid_id(value):
        raise ValueError("操作编号须为非全零的 32 位小写十六进制")
    return value


def _invalid() -> HolaTransportError:
    return HolaTransportError("应用数据响应不完整或与请求不符，请核对原操作")


def _time(row: dict) -> datetime:
    value = row.get("updatedUtc")
    try:
        if isinstance(value, str) and "T" in value:
            result = datetime.fromisoformat(value)
            if result.utcoffset() == timedelta():
                return result
    except ValueError:
        pass
    raise _invalid()


@dataclass(frozen=True, slots=True)
class CloudSlot:
    slot: str
    version: str
    size: int
    updated_utc: datetime


@dataclass(frozen=True, slots=True)
class CloudSave:
    slot: str
    version: str
    data: bytes = field(repr=False)
    updated_utc: datetime


@dataclass(frozen=True, slots=True)
class CloudReceipt(CloudSlot):
    operation_id: str


class _Cloud:
    def __init__(self, api: _Transport):
        self._api = api
        self._versions: dict[str, str] = {}
        self._lock = Lock()

    def list(self) -> list[CloudSlot]:
        """列出存档摘要。不会将未读取的存档标记为可覆盖。"""
        rows = self._api._request("GET", _CLOUD, array=True)
        slots: dict[str, CloudSlot] = {}
        for row in rows:
            if (not isinstance(row, dict) or not _valid_key(row.get("slot")) or row["slot"] in slots
                    or not _valid_id(row.get("version")) or not _valid_int(row.get("size"), 0, _MAX_BYTES)
                    or len(slots) >= 16):
                raise _invalid()
            slots[row["slot"]] = CloudSlot(row["slot"], row["version"], row["size"], _time(row))
        return list(slots.values())

    def _remember(self, slot: str, previous: str, version: str) -> None:
        # A slow response or a replay of an older operation must not roll back a newer observation.
        _remaining()
        with self._lock:
            if self._versions.get(slot, previous) == previous:
                self._versions[slot] = version

    def load(self, slot: str) -> CloudSave | None:
        """读取二进制存档。仅在站点明确确认缺档时返回 None。"""
        path = _CLOUD + "/" + _key(slot)
        with self._lock:
            previous = self._versions.get(slot, "")
        try:
            row = self._api._request("GET", path)
        except HolaApiError as error:
            if error.status_code == 404 and error.code == "cloud_save_not_found":
                return None
            raise
        encoded = row.get("data")
        if (row.get("slot") != slot or not _valid_id(row.get("version")) or not isinstance(encoded, str)
                or len(encoded) > (_MAX_BYTES + 2) // 3 * 4):
            raise _invalid()
        try:
            data = b64decode(encoded, validate=True)
        except ValueError:
            raise _invalid() from None
        if len(data) > _MAX_BYTES or b64encode(data).decode("ascii") != encoded:
            raise _invalid()
        result = CloudSave(slot, row["version"], data, _time(row))
        self._remember(slot, previous, result.version)
        return result

    def save(self, slot: str, data: bytes, *, expected_version: str | None = None,
             operation_id: str | None = None) -> CloudReceipt:
        """按最近读取或保存的版本写入，空版本仅创建。同号重试请显式传原版本。"""
        path = _CLOUD + "/" + _key(slot)
        if not isinstance(data, bytes) or len(data) > _MAX_BYTES:
            raise ValueError("存档必须为不超过 1 MiB 的 bytes")
        if expected_version is None:
            with self._lock:
                expected_version = self._versions.get(slot, "")
        if expected_version != "" and not _valid_id(expected_version):
            raise ValueError("请提供上次读取或保存的版本，或用空字符串创建存档")
        op = _operation(operation_id)
        with _writing(op):
            row = self._api._request("PUT", path, content_type="application/json", body={
                "operationId": op, "expectedVersion": expected_version, "data": b64encode(data).decode("ascii"),
            })
            if (row.get("operationId") != op or row.get("slot") != slot or not _valid_id(row.get("version"))
                    or row["version"] == expected_version or not _valid_int(row.get("size"), len(data), len(data))):
                raise _invalid()
            result = CloudReceipt(slot, row["version"], len(data), _time(row), op)
            self._remember(slot, expected_version, result.version)
            return result


@dataclass(frozen=True, slots=True)
class Achievement:
    key: str
    progress: int
    target: int
    updated_utc: datetime

    @property
    def unlocked(self) -> bool:
        return self.progress == self.target


@dataclass(frozen=True, slots=True)
class AchievementReceipt(Achievement):
    operation_id: str


class _Achievements:
    def __init__(self, api: _Transport):
        self._api = api

    def list(self) -> list[Achievement]:
        """列出当前账号在本应用的成就进度。"""
        rows = self._api._request("GET", _ACHIEVEMENTS, array=True)
        items: dict[str, Achievement] = {}
        for row in rows:
            if (not isinstance(row, dict) or not _valid_key(row.get("key")) or row["key"] in items
                    or not _valid_int(row.get("target"), 1) or not _valid_int(row.get("progress"), 0, row["target"])
                    or len(items) >= 128):
                raise _invalid()
            items[row["key"]] = Achievement(row["key"], row["progress"], row["target"], _time(row))
        return list(items.values())

    def report(self, key: str, progress: int, target: int, *, operation_id: str | None = None) -> AchievementReceipt:
        """上报累计进度，首次确定目标，后续只能提升进度。"""
        path = _ACHIEVEMENTS + "/" + _key(key)
        if not _valid_int(target, 1) or not _valid_int(progress, 0, target):
            raise ValueError("目标为 1～10 亿的整数，累计进度应在 0 与目标之间")
        op = _operation(operation_id)
        with _writing(op):
            row = self._api._request("PUT", path, content_type="application/json",
                                     body={"operationId": op, "progress": progress, "target": target})
            if (row.get("operationId") != op or row.get("key") != key
                    or not _valid_int(row.get("target"), target, target)
                    or not _valid_int(row.get("progress"), progress, target)):
                raise _invalid()
            return AchievementReceipt(key, row["progress"], target, _time(row), op)

    def unlock(self, key: str, *, target: int = 1, operation_id: str | None = None) -> AchievementReceipt:
        """完成成就。已有进度时请提供最初的目标。"""
        return self.report(key, target, target, operation_id=operation_id)


@dataclass(frozen=True, slots=True)
class AppLeaderboardEntry:
    rank: int
    name: str
    score: int
    is_me: bool


@dataclass(frozen=True, slots=True)
class Leaderboard:
    board: str
    season: str
    audience: str
    entries: tuple[AppLeaderboardEntry, ...]


@dataclass(frozen=True, slots=True)
class ScoreReceipt:
    operation_id: str
    board: str
    score: int
    best_score: int
    season: str
    season_best_score: int


class _Leaderboards:
    def __init__(self, api: _Transport):
        self._api = api

    def get(self, board: str, *, audience: str = "global", season: str = "all", limit: int = 20) -> Leaderboard:
        """获取全站或好友榜，season 可指定 UTC 自然月 YYYY-MM。"""
        path = _BOARDS + _key(board)
        if audience not in ("global", "friends") or not _valid_int(limit, 1, 100):
            raise ValueError("范围为 global 或 friends，条数须为 1～100")
        if season != "all" and (not isinstance(season, str) or not _MONTH.fullmatch(season)):
            raise ValueError("赛季为 all 或 YYYY-MM")
        row = self._api._request("GET", path, query={"audience": audience, "season": season, "limit": limit})
        entries = row.get("entries")
        if (row.get("board") != board or row.get("season") != season or row.get("audience") != audience
                or not isinstance(entries, list) or len(entries) > limit):
            raise _invalid()
        result: list[AppLeaderboardEntry] = []
        seen_me = False
        for rank, item in enumerate(entries, 1):
            if (not isinstance(item, dict) or not _valid_int(item.get("rank"), rank, rank)
                    or not _valid_int(item.get("score"), 0, result[-1].score if result else _MAX_VALUE)
                    or not isinstance(item.get("name"), str) or not item["name"].strip()
                    or type(item.get("isMe")) is not bool or (seen_me and item["isMe"])):
                raise _invalid()
            seen_me |= item["isMe"]
            result.append(AppLeaderboardEntry(rank, item["name"], item["score"], item["isMe"]))
        return Leaderboard(board, season, audience, tuple(result))

    def submit(self, board: str, score: int, *, operation_id: str | None = None) -> ScoreReceipt:
        """同时提交到全期和当月榜，保留最高分。"""
        path = _BOARDS + _key(board)
        if not _valid_int(score):
            raise ValueError("分数须为 0～10 亿的整数")
        op = _operation(operation_id)
        with _writing(op):
            row = self._api._request("POST", path, content_type="application/json",
                                     body={"operationId": op, "score": score})
            if (row.get("operationId") != op or row.get("board") != board
                    or not _valid_int(row.get("score"), score, score) or not _valid_int(row.get("bestScore"), score)
                    or not _valid_int(row.get("seasonBestScore"), score, row["bestScore"])
                    or not isinstance(row.get("season"), str) or not _MONTH.fullmatch(row["season"])):
                raise _invalid()
            return ScoreReceipt(op, board, score, row["bestScore"], row["season"], row["seasonBestScore"])


class _AsyncCloud(_AsyncResource[_Cloud]):
    list = _async_method(_Cloud.list)
    load = _async_method(_Cloud.load)
    save = _async_write(_Cloud.save)


class _AsyncAchievements(_AsyncResource[_Achievements]):
    list = _async_method(_Achievements.list)
    report = _async_write(_Achievements.report)
    unlock = _async_write(_Achievements.unlock)


class _AsyncLeaderboards(_AsyncResource[_Leaderboards]):
    get = _async_method(_Leaderboards.get)
    submit = _async_write(_Leaderboards.submit)


@dataclass(frozen=True, slots=True)
class AppFriend:
    """仅包含在本应用可见的资料和游玩状态。"""
    id: str
    name: str
    avatar: str
    is_playing: bool


@dataclass(frozen=True, slots=True)
class FriendPage:
    items: tuple[AppFriend, ...]
    next: str | None

    def __iter__(self):
        return iter(self.items)


def _friend_text(value: object) -> bool:
    return isinstance(value, str) and bool(value.strip()) and len(value) <= 450 and all(
        ord(c) >= 32 and not 127 <= ord(c) <= 159 for c in value)


class _Friends:
    def __init__(self, api, pipe, owner: str) -> None:
        self._api, self._pipe, self._owner = api, pipe, owner

    def _read(self, query: dict[str, str]) -> FriendPage:
        if not all(_friend_text(v) for v in query.values()):
            raise ValueError("好友账号或分页位置无效")
        page = self._api._request("GET", "/api/platform/friends", query=query)
        rows, cursor = page.get("items"), page.get("next")
        if not isinstance(rows, list) or len(rows) > (1 if "userId" in query else 40):
            raise _invalid()
        seen = {self._owner, query.get("after")}
        items: list[AppFriend] = []
        for row in rows:
            if (not isinstance(row, dict) or not all(_friend_text(row.get(k)) for k in ("id", "name", "avatar"))
                    or type(row.get("isPlaying")) is not bool or row["id"] in seen
                    or ("userId" in query and row["id"] != query["userId"])):
                raise _invalid()
            seen.add(row["id"])
            items.append(AppFriend(row["id"], row["name"], row["avatar"], row["isPlaying"]))
        if cursor is not None and (len(items) != 40 or cursor != items[-1].id):
            raise _invalid()
        return FriendPage(tuple(items), cursor)

    def list(self, *, after: str | None = None) -> FriendPage:
        """每页最多 40 人，传入上一页的 next 继续。"""
        return self._read({} if after is None else {"after": after})

    def get(self, user_id: str) -> AppFriend | None:
        items = self._read({"userId": user_id}).items
        return items[0] if items else None

    def is_friend(self, user_id: str) -> bool:
        return self.get(user_id) is not None

    def open_profile(self, user_id: str) -> bool:
        """仅在用户点击时请 Hola Chat 打开玩家主页。"""
        return self.is_friend(user_id) and self._pipe.request("friend_profile", userId=user_id, timeout=60)["opened"]


class _AsyncFriends(_AsyncResource[_Friends]):
    list = _async_method(_Friends.list)
    get = _async_method(_Friends.get)
    is_friend = _async_method(_Friends.is_friend)
    open_profile = _async_method(_Friends.open_profile)
