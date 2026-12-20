"""Farm handles retain the version and target from a single explicit read."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import datetime
from itertools import islice

from . import client as _api, models
from ._cards import _length
from ._helpers import _Unset, _integer
from ._operations import _async_write, _number, _writing
from ._transport import HolaTransportError
from ._workflows import _AsyncResource, _run


@dataclass(frozen=True, slots=True)
class FarmResult:
    succeeded: bool
    message: str
    operation_id: str
    raw: models.FarmResult = field(repr=False)


@dataclass(frozen=True, slots=True)
class _Commands:
    resource: _api.Farm
    version: int
    owner: bool

    def execute(self, action: models.FarmAction, operation_id: str | None,
                item_id: str | None = None, slots: list[int] | None = None) -> FarmResult:
        if not self.owner:
            raise ValueError("请先读取本人的农场")
        op = _number(operation_id)
        if not op.strip() or not 8 <= _length(op) <= 80:
            raise ValueError("农场操作编号须为 8～80 个 UTF-16 代码单元")
        with _writing(op):
            result = self.resource.execute(
                operation_id=op, version=self.version, action=action,
                item_id=item_id if item_id is not None else _Unset.OMIT,
                slots=[*slots] if slots is not None else _Unset.OMIT)
            if type(result.get("succeeded")) is not bool or not isinstance(result.get("message"), str):
                raise HolaTransportError("农场回执不完整，请按原操作编号核对")
            return FarmResult(result["succeeded"], result["message"], op, result)


@dataclass(frozen=True, slots=True)
class Seed:
    id: str
    name: str | None
    code: str | None
    quantity: int
    raw: models.FarmInventoryPageSeedsItem = field(repr=False)
    _commands: _Commands = field(repr=False, compare=False)

    def plant(self, slots: Iterable[int], *, operation_id: str | None = None) -> FarmResult:
        targets = list(islice(slots, 17))
        if (not 1 <= len(targets) <= 16 or any(type(s) is not int or not 1 <= s <= 16 for s in targets)
                or len(set(targets)) != len(targets) or not self.id):
            raise ValueError("请选择种子批次和不重复的地块编号")
        return self._commands.execute("Plant", operation_id, self.id, targets)


@dataclass(frozen=True, slots=True)
class Plot:
    slot: int
    unlocked: bool
    season_id: str | None
    is_mature: bool
    can_water: bool
    raw: models.FarmSnapshotPlotsItem = field(repr=False)
    _commands: _Commands = field(repr=False, compare=False)

    def water(self, *, operation_id: str | None = None) -> FarmResult:
        if not self.season_id:
            raise ValueError("当前地块没有种植季")
        return self._commands.execute("Water", operation_id, self.season_id, [self.slot])

    def harvest(self, *, operation_id: str | None = None) -> FarmResult:
        return self._commands.execute("Harvest", operation_id, slots=[self.slot])


@dataclass(frozen=True, slots=True)
class Inventory:
    seeds: tuple[Seed, ...]
    raw: models.FarmInventoryPage = field(repr=False)


def _plot(commands: _Commands, row: models.FarmSnapshotPlotsItem, now: datetime) -> Plot:
    slot = _integer(row["slot"], "地块编号")
    if slot <= 0:
        raise HolaTransportError("地块编号无效，请重新读取农场")
    occupied = bool(row["unlocked"] and row["seasonId"] and row["matureUtc"])
    mature = occupied and datetime.fromisoformat(row["matureUtc"] or "") <= now
    water = occupied and not mature and _integer(row["waterCount"], "浇水次数") < _integer(row["maxWaters"], "浇水上限")
    return Plot(slot, row["unlocked"], row["seasonId"], mature, water, row, commands)


class FarmView:
    """地块状态以本次查询的服务端时间为准。写入后再次调用 farm.load() 更新快照。"""

    def __init__(self, resource: _api.Farm, raw: models.FarmSnapshot):
        self.raw = raw
        self.version = _integer(raw.get("version"), "农场版本")
        self._commands = _Commands(resource, self.version, raw.get("isOwner") is True)
        try:
            self.server_utc = datetime.fromisoformat(raw["serverUtc"])
            self.plots = tuple(_plot(self._commands, row, self.server_utc) for row in raw["plots"])
        except (KeyError, ValueError, TypeError) as exc:
            raise HolaTransportError("农场快照不完整，请重新查询") from exc

    def inventory(self, *, page: int = 1) -> Inventory:
        if type(page) is not int or not 1 <= page <= 10_000:
            raise ValueError("库存页码须为 1～10000 的整数")
        raw = self._commands.resource.get_inventory(page=page)
        try:
            if (_integer(raw.get("page"), "库存页") != page or not isinstance(raw.get("seeds"), list)
                    or any(not seed["id"].strip() for seed in raw["seeds"])):
                raise HolaTransportError("种子库存不完整，请重新查询")
            seeds = tuple(Seed(seed["id"], seed["crop"].get("name"), seed["crop"].get("code"),
                               _integer(seed["quantity"], "种子数量"), seed, self._commands)
                          for seed in raw["seeds"])
        except (AttributeError, KeyError, TypeError) as exc:
            raise HolaTransportError("种子库存不完整，请重新查询") from exc
        return Inventory(seeds, raw)

    def plot(self, slot: int) -> Plot:
        for plot in self.plots:
            if type(slot) is int and plot.slot == slot:
                return plot
        raise KeyError(slot)

    def water_all(self, *, operation_id: str | None = None) -> FarmResult:
        return self._commands.execute("Water", operation_id)

    def harvest_all(self, *, operation_id: str | None = None) -> FarmResult:
        return self._commands.execute("Harvest", operation_id)


class AsyncSeed(_AsyncResource[Seed]):
    def __init__(self, seed: Seed):
        super().__init__(seed)
        self.id, self.name, self.code, self.quantity, self.raw = seed.id, seed.name, seed.code, seed.quantity, seed.raw

    plant = _async_write(Seed.plant)


class AsyncPlot(_AsyncResource[Plot]):
    def __init__(self, plot: Plot):
        super().__init__(plot)
        self.slot, self.unlocked, self.season_id = plot.slot, plot.unlocked, plot.season_id
        self.is_mature, self.can_water, self.raw = plot.is_mature, plot.can_water, plot.raw

    water = _async_write(Plot.water)
    harvest = _async_write(Plot.harvest)


@dataclass(frozen=True, slots=True)
class AsyncInventory:
    seeds: tuple[AsyncSeed, ...]
    raw: models.FarmInventoryPage = field(repr=False)


class AsyncFarmView(_AsyncResource[FarmView]):
    def __init__(self, snapshot: FarmView):
        super().__init__(snapshot)
        self.version, self.server_utc, self.raw = snapshot.version, snapshot.server_utc, snapshot.raw
        self.plots = tuple(AsyncPlot(plot) for plot in snapshot.plots)

    async def inventory(self, *, page: int = 1) -> AsyncInventory:
        inventory = await _run(self._sync.inventory, page=page)
        return AsyncInventory(tuple(AsyncSeed(seed) for seed in inventory.seeds), inventory.raw)

    def plot(self, slot: int) -> AsyncPlot:
        return AsyncPlot(self._sync.plot(slot))

    water_all = _async_write(FarmView.water_all)
    harvest_all = _async_write(FarmView.harvest_all)


class Farm:
    def __init__(self, resource: _api.Farm):
        self._resource = resource

    def load(self) -> FarmView:
        """读取本人农场的一份快照，操作始终使用此版本。"""
        return FarmView(self._resource, self._resource.get())


class AsyncFarm(_AsyncResource[Farm]):
    async def load(self) -> AsyncFarmView:
        return AsyncFarmView(await _run(self._sync.load))
