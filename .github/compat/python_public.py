"""Compare two trusted Python SDK trees without installing either package."""

import argparse
import ast
from dataclasses import fields, is_dataclass
from functools import cached_property
import importlib.util
import inspect
from pathlib import Path
import sys
import tomllib
from tempfile import TemporaryDirectory
from textwrap import dedent
from types import UnionType
from typing import Literal, Union, get_args, get_origin, get_type_hints, is_typeddict


def load(root: Path, alias: str) -> dict[str, object]:
    # Keep each version's relative imports, inherited methods and forward references isolated.
    src = root / "src" / "hola_sdk"
    if not (src / "py.typed").is_file():
        raise ValueError(f"Missing typing marker in {src}")
    spec = importlib.util.spec_from_file_location(alias, src / "__init__.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[alias] = module
    spec.loader.exec_module(module)
    exports = {f"hola_sdk.{name}": getattr(module, name) for name in module.__all__}
    # The public API includes platform.store.purchase etc., even though the
    # implementing types are private. Inspect the bindings without opening IPC.
    for name in ("HolaPlatform", "AsyncHolaPlatform"):
        platform = exports.get(f"hola_sdk.{name}")
        if platform is None:
            continue
        init = platform.__init__
        for node in ast.walk(ast.parse(dedent(inspect.getsource(init)))):
            if not isinstance(node, ast.Assign) or len(node.targets) != 1:
                continue
            target = node.targets[0]
            if not (isinstance(target, ast.Attribute) and isinstance(target.value, ast.Name)
                    and target.value.id == "self" and not target.attr.startswith("_") and target.attr != "app"):
                continue
            call = node.value
            resource = (init.__globals__.get(call.func.id) if isinstance(call, ast.Call)
                        and isinstance(call.func, ast.Name) else None)
            if not inspect.isclass(resource):
                raise ValueError(f"Review platform resource binding: {name}.{target.attr}")
            exports[f"hola_sdk.{name}.{target.attr}"] = resource
    for part in ("client", "models", "async_client", "app"):
        # The asynchronous client shipped in 1.2. High-level resources are
        # imported into app from 1.3 and have a separate public method set.
        if part in {"async_client", "app"} and not (src / f"{part}.py").is_file():
            continue
        submodule = importlib.import_module(f"{alias}.{part}")
        for name, value in vars(submodule).items():
            if name.startswith("_"):
                continue
            # Ignore imports from the standard library, e.g. TypedDict and cached_property.
            if (getattr(value, "__module__", "").startswith(alias + ".")
                    or get_origin(value) is not None or name == "API_VERSION"):
                exports[f"hola_sdk.{part}.{name}"] = value
    return exports


def alternatives(annotation) -> frozenset[str]:
    # get_args(Callable[[Model], None]) exposes its ordered parameters as a list.
    # Comparing repr(list) would mistake the two import aliases for different models.
    if isinstance(annotation, list):
        return frozenset(["[" + ", ".join(" | ".join(sorted(alternatives(t))) for t in annotation) + "]"])
    """Resolve aliases and ignore ordering in unions and literal choices."""
    origin = get_origin(annotation)
    args = get_args(annotation)
    if origin in (Union, UnionType):
        return frozenset().union(*(alternatives(arg) for arg in args))
    if origin is Literal:
        return frozenset(f"Literal[{arg!r}]" for arg in args)
    value = origin or annotation
    module = getattr(value, "__module__", "")
    package, _, part = module.partition(".")
    if package in ("_baseline", "_candidate"):
        module = f"hola_sdk.{part}"
    name = f"{module}.{getattr(value, '__qualname__', repr(value))}"
    if args:
        name += "[" + ", ".join(" | ".join(sorted(alternatives(arg))) for arg in args) + "]"
    return frozenset([name])


def methods(cls, path):
    for name, member in inspect.getmembers_static(cls):
        if name == "__init__" and path.startswith(("hola_sdk.HolaPlatform.", "hola_sdk.AsyncHolaPlatform.")):
            continue  # Resource constructors are internal and may use type-checking-only imports.
        if name.startswith("_") and name not in {"__init__", "__enter__", "__exit__", "__aenter__", "__aexit__"}:
            continue
        if isinstance(member, cached_property):
            yield name, ("property", member.func)
        elif isinstance(member, property):
            yield name, ("property", member.fget)
        elif isinstance(member, (classmethod, staticmethod)):
            yield name, (type(member).__name__, member.__func__)
        elif inspect.isfunction(member):
            yield name, ("method", member)


def returned_models(exports):
    """A Literal extension is safe for inputs, but may break exhaustive result handling."""
    models = set()

    def visit(annotation):
        if is_typeddict(annotation):
            if annotation not in models:
                models.add(annotation)
                for field in get_type_hints(annotation).values():
                    visit(field)
        else:
            for arg in get_args(annotation):
                visit(arg)

    for path, item in exports.items():
        if inspect.isclass(item) and not is_typeddict(item):
            for _, (_, method) in methods(item, path):
                visit(get_type_hints(method).get("return"))
        elif inspect.isfunction(item):
            visit(get_type_hints(item).get("return"))
    return models


def instance_fields(cls):
    if is_dataclass(cls):
        # Generated constructors have no source for inspect.getsource().
        return {field.name for field in fields(cls) if not field.name.startswith("_")}
    # Exception attributes are assigned in the handwritten constructor, not in annotations.
    if not inspect.isfunction(cls.__init__):
        return set()
    tree = ast.parse(dedent(inspect.getsource(cls.__init__)))
    return {node.attr for node in ast.walk(tree)
            if isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store)
            and isinstance(node.value, ast.Name) and node.value.id == "self"
            and not node.attr.startswith("_")}


# Existing integer calls still receive integers. Only these amounts can now also
# carry Decimal on sites that support the 2026-12-29 fruit contract.
MONEY_OUTPUTS = {"hola_sdk.models." + field for field in """
BistroHome.balance CollectionOrderView.amount CollectionResultOrder.amount DailyCultivationResult.balance
DrawingHeartbeat.balance DrawingRoomView.balance FarmResult.balance FarmSnapshot.balance
FishingHome.balance FishingResult.balance FruitBalance.balance FruitStatement.expense
FruitStatement.income FruitStatementItem.amount FruitStatementItem.balanceAfter FruitWallet.balance
LeaderboardPageItem.score NotificationItemWallet.amount NotificationItemWallet.balanceAfter
RedPacketClaimItem.amount ScratchOverview.balance ScratchOverviewPendingTicket.balanceAfter
ScratchPurchaseResult.balance ScratchPurchaseResultTicket.balanceAfter ScratchRevealResult.balance
ScratchRevealResultTicket.balanceAfter ScratchTicketItem.balanceAfter ScratchTicketPageItem.balanceAfter
SkinGiftReceipt.balance SkinShopReceipt.balance SkinShopView.balance SkinShopViewPendingDraw.balance
SkinShopViewPendingDrawExpected.balance
""".split()} | {"hola_sdk.client.Wallet.get_balance return", "hola_sdk.async_client.AsyncWallet.get_balance return",
                "hola_sdk.app.Wallet.balance return", "hola_sdk.app.AsyncWallet.balance return"}


class Comparison:
    def __init__(self, *, platform_upgrade=False, fruit_upgrade=False):
        self.fruit_upgrade = fruit_upgrade
        self.expanded_amounts = set()
        self.platform_upgrade = platform_upgrade
        self.errors = []
        self.additions = set()

    def common(self, path, old, new):
        for name in sorted(old.keys() - new.keys()):
            self.errors.append(f"{path}.{name} removed")
        self.additions.update(f"{path}.{key}" for key in new.keys() - old.keys())
        return sorted(old.keys() & new.keys())

    def annotation(self, path, old, new, *, input_only=False):
        before, after = alternatives(old), alternatives(new)
        if (self.platform_upgrade and path in ("hola_sdk.HolaPlatform.__init__.session",
                                               "hola_sdk.AsyncHolaPlatform.__init__.session")
                and before == {"hola_sdk._oauth._Session"} and after == {"hola_sdk._session._Session"}):
            return
        if before == after:
            return
        if (self.fruit_upgrade and path in MONEY_OUTPUTS and alternatives(int) <= before
                and after == before | {"decimal.Decimal"}):
            self.expanded_amounts.add(path)
            return
        # Mapping is covariant in its values. This widens only accepted order
        # amounts, while keeping the same read-only string keys.
        if (input_only and path in ("hola_sdk.app.Payments.get_many.expected_amounts",
                                    "hola_sdk.app.AsyncPayments.get_many.expected_amounts")
                and before == {"collections.abc.Mapping[builtins.str, builtins.int]"}
                and after == {"collections.abc.Mapping[builtins.str, builtins.int | decimal.Decimal]"}):
            self.additions.add(path)
            return
        if input_only and before < after:
            self.additions.add(path)
        else:
            changes = []
            if before - after:
                changes.append("removed " + " | ".join(sorted(before - after)))
            if after - before:
                changes.append("added " + " | ".join(sorted(after - before)))
            self.errors.append(f"{path} changed type ({', '.join(changes)})")

    def signature(self, path, old, new):
        if (inspect.iscoroutinefunction(old) != inspect.iscoroutinefunction(new) or
                inspect.isasyncgenfunction(old) != inspect.isasyncgenfunction(new)):
            self.errors.append(f"{path} changed sync/async behavior")
        a, b = inspect.signature(old).parameters, inspect.signature(new).parameters
        if self.platform_upgrade and path in ("hola_sdk.HolaPlatform.connect", "hola_sdk.AsyncHolaPlatform.connect"):
            a = {key: value for key, value in a.items() if key not in ("base_url", "client_id", "scopes")}
        old_types, new_types = get_type_hints(old), get_type_hints(new)
        p = inspect.Parameter
        positional = (p.POSITIONAL_ONLY, p.POSITIONAL_OR_KEYWORD)
        old_order = [key for key in a if a[key].kind in positional]
        new_order = [key for key in b if b[key].kind in positional]
        if old_order != new_order[:len(old_order)]:
            self.errors.append(f"{path} changed positional parameters {old_order} to {new_order}")
        for key in b.keys() - a.keys():
            if b[key].default is p.empty and b[key].kind not in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
                self.errors.append(f"{path}.{key} added required parameter")
        for key in self.common(path, a, b):
            label = f"{path}.{key}"
            if a[key].kind != b[key].kind:
                self.errors.append(f"{label} changed parameter kind")
            if a[key].default is not p.empty and b[key].default is p.empty:
                self.errors.append(f"{label} became required")
            elif a[key].default is p.empty and b[key].default is not p.empty:
                self.additions.add(label)
            elif repr(a[key].default) != repr(b[key].default):
                self.errors.append(f"{label} changed default from {a[key].default!r} to {b[key].default!r}")
            self.annotation(label, old_types.get(key, p.empty), new_types.get(key, p.empty), input_only=True)
        self.annotation(f"{path} return", old_types.get("return", p.empty), new_types.get("return", p.empty))

    def model(self, path, old, new, returned):
        a, b = get_type_hints(old), get_type_hints(new)
        for field in new.__required_keys__ - a.keys():
            self.errors.append(f"{path}.{field} added required field")
        for field in self.common(path, a, b):
            if (field in old.__required_keys__) != (field in new.__required_keys__):
                self.errors.append(f"{path}.{field} changed requiredness")
            self.annotation(f"{path}.{field}", a[field], b[field], input_only=not returned)

    def resource(self, path, old, new):
        if issubclass(old, Exception):
            if not issubclass(new, Exception) or old.__base__.__name__ != new.__base__.__name__:
                self.errors.append(f"{path} changed exception hierarchy")
        self.common(path, dict.fromkeys(instance_fields(old)), dict.fromkeys(instance_fields(new)))
        a, b = dict(methods(old, path)), dict(methods(new, path))
        if self.platform_upgrade and path in ("hola_sdk.HolaApp", "hola_sdk.AsyncHolaApp",
                                             "hola_sdk.HolaPlatform", "hola_sdk.AsyncHolaPlatform"):
            a.pop("revoke", None)
        for key in self.common(path, a, b):
            if a[key][0] != b[key][0]:
                self.errors.append(f"{path}.{key} changed member kind")
            self.signature(f"{path}.{key}", a[key][1], b[key][1])

    def compare(self, old, new):
        if self.platform_upgrade:
            for name in ("hola_sdk.HolaOAuth", "hola_sdk.AsyncHolaOAuth", "hola_sdk.HolaOAuthError"):
                old.pop(name, None)
        returned = returned_models(old)
        seen = set()
        for key in self.common("exports", old, new):
            a, b = old[key], new[key]
            if (id(a), id(b)) in seen:
                continue  # e.g. HolaClient is also re-exported at package level.
            seen.add((id(a), id(b)))
            if is_typeddict(a) and is_typeddict(b):
                self.model(key, a, b, a in returned)
            elif inspect.isclass(a) and inspect.isclass(b) and not (is_typeddict(a) or is_typeddict(b)):
                self.resource(key, a, b)
            elif inspect.isfunction(a) and inspect.isfunction(b):
                self.signature(key, a, b)
            elif get_origin(a) is not None or get_origin(b) is not None:
                self.annotation(key, a, b, input_only=True)
            elif type(a) is not type(b) or inspect.isclass(a):
                self.errors.append(f"{key} changed export kind")


def compare(baseline, candidate):
    def version(root):
        project = root / "pyproject.toml"
        if not project.is_file():
            return (0, 0)
        value = tomllib.loads(project.read_text(encoding="utf-8-sig"))["project"]["version"]
        return tuple(int(part) for part in value.split(".")[:2])

    previous, current = version(baseline), version(candidate)
    result = Comparison(platform_upgrade=previous[0] == 1 and current[0] == 2,
                        fruit_upgrade=(1, 0) <= previous < (2, 5) <= current < (3, 0))
    try:
        result.compare(load(baseline, "_baseline"), load(candidate, "_candidate"))
    finally:
        for key in list(sys.modules):
            if key.partition(".")[0] in ("_baseline", "_candidate"):
                del sys.modules[key]
    return result


def self_test():
    from decimal import Decimal
    field = "hola_sdk.models.CollectionOrderView.amount"
    for path, upgrade, new_type, accepted in [
        (field, True, int | Decimal, True), (field, True, Decimal, False),
        (field, True, int | float, False), (field, False, int | Decimal, False),
        (field + "Changed", True, int | Decimal, False),
    ]:
        probe = Comparison(fruit_upgrade=upgrade)
        probe.annotation(path, int, new_type)
        if bool(probe.errors) == accepted:
            raise AssertionError(f"Unexpected decimal change: {path}")

    def old(base_url, client_id, *, scopes=(), timeout=60): pass
    def new(*, timeout=60): pass

    for upgrade, owner, expected in ((True, "HolaPlatform", False), (False, "HolaPlatform", True),
                                     (True, "HolaClient", True)):
        probe = Comparison(platform_upgrade=upgrade)
        probe.signature("hola_sdk." + owner + ".connect", old, new)
        if bool(probe.errors) != expected:
            raise AssertionError("The 1.x -> 2.x exception must only cover the retired login API.")

    files = {
        "__init__.py": ('from .client import Client, Error\nfrom ._platform import HolaPlatform, AsyncHolaPlatform\n'
                        '__all__ = ["Client", "Error", "HolaPlatform", "AsyncHolaPlatform"]'),
        "_platform.py": dedent("""\
            class _Store:
                def __init__(self, pipe: "InternalPipe"): pass
                def purchase(self, *, operation_id: str = "") -> int: pass
            class _User:
                async def get_server_ticket(self, challenge: str) -> str: pass
            class HolaPlatform:
                def __init__(self, pipe):
                    self.store = _Store(pipe)
            class AsyncHolaPlatform:
                def __init__(self):
                    self.user = _User()
            """),
        "py.typed": "",
        "client.py": dedent("""\
            from functools import cached_property
            from typing import Callable, Literal
            from .models import Result
            class Error(Exception):
                def __init__(self, code: str):
                    self.code = code
            class _Transport:
                def __init__(self, token: str, *, timeout: int = 60): pass
            class Client(_Transport):
                @cached_property
                def media(self) -> "Media": pass
            class Media:
                def upload(self, callback: Callable[[Result], None]): pass
                def send(self, first: int, last: int, *, kind: Literal["jpg", "gif"]) -> list[Result]: pass
            """),
        "app.py": dedent("""\
            from dataclasses import dataclass
            @dataclass(frozen=True, slots=True)
            class SentMessage:
                message_id: str
            class User:
                def reply(self, text: str) -> SentMessage: pass
            """),
        "models.py": dedent("""\
            from typing import Literal, NotRequired, TypedDict
            Item = TypedDict("Item", {"id": int, "meta": NotRequired[str], "state": Literal["ok", "error"]})
            Result = TypedDict("Result", {"items": list[Item]})
            """),
    }
    cases = [
        ("", "", 0),
        ('"jpg", "gif"', '"gif", "jpg"', 0),
        ('"jpg", "gif"', '"gif", "jpg", "png"', 1),
        ("]) ->", "], extra: int | None = None) ->", 1),
        ('"id": int', '"id": int, "size": NotRequired[int]', 1),
        ('"Client", "Error"', '"Client"', -1),
        ('operation_id: str = ""', 'op: str = ""', -1),
        ("async def get_server_ticket", "def get_server_ticket", -1),
        ("challenge: str", "challenge: bytes", -1),
        ("def purchase", "def checkout", -1),
        ("InternalPipe", "RenamedInternalPipe", 0),
        ("self.code = code", "self.other = code", -1),
        ("timeout: int = 60", "timeout: int = 30", -1),
        ("timeout: int = 60", "timeout: int", -1),
        ("token: str, *,", "token: str,", -1),
        ("@cached_property", "", -1),
        ("def send", "async def send", -1),
        ("message_id: str", "message_id: int", -1),
        ("def reply", "def respond", -1),
        ("def reply", "async def reply", -1),
        ("Callable[[Result]", "Callable[[str]", -1),
        ('"jpg", "gif"', '"gif"', -1),
        ("first: int, last: int", "last: int, first: int", -1),
        ("first: int", "start: int", -1),
        ("]) ->", "], extra: int) ->", -1),
        ("list[Result]", "Result", -1),
        ('"id": int', '"id": str', -1),
        ('"id": int', '"id": int, "size": int', -1),
        ("NotRequired[str]", "str", -1),
        ('"ok", "error"', '"ok", "error", "pending"', -1),
    ]
    with TemporaryDirectory() as tmp:
        for index, (before, after, expected) in enumerate(cases):
            root = Path(tmp) / str(index)
            src = root / "src" / "hola_sdk"
            src.mkdir(parents=True)
            for name, source in files.items():
                (src / name).write_text(source.replace(before, after), encoding="utf-8")
            result = compare(Path(tmp) / "0", root)
            if (-1 if result.errors else len(result.additions)) != expected:
                raise AssertionError((before, after, result.errors, result.additions))
    print(f"Passed {len(cases)} Python public API checks.")


def main():
    if sys.argv[1:] == ["--self-test"]:
        self_test()
        return 0
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("candidate", type=Path)
    args = parser.parse_args()
    try:
        result = compare(args.baseline, args.candidate)
    except (AttributeError, ImportError, NameError, OSError, SyntaxError, TypeError, ValueError) as exc:
        print(f"Cannot inspect Python SDK: {exc}", file=sys.stderr)
        return 2
    if result.errors:
        print(*result.errors, sep="\n", file=sys.stderr)
        return 1
    if result.expanded_amounts:
        print(f"NOTICE: {len(result.expanded_amounts)} amount outputs also accept Decimal on precision-aware sites")
    print(f"PUBLIC_ADDITIONS={len(result.additions)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
