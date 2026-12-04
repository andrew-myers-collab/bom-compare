"""Data model, errors, and print formatting for bom_compare."""
from contextlib import contextmanager
from dataclasses import dataclass, field as dc_field
from decimal import Decimal, ROUND_HALF_UP, localcontext


class BomError(Exception):
    """Base error. The CLI prints it and exits with code 2."""


class LoadError(BomError):
    """A file or column problem."""


class CycleError(BomError):
    """The structure has a cycle."""


class UnknownItem(BomError):
    """The item is not in the snapshot."""


@contextmanager
def precise():
    """Use a wide decimal context so sums and products stay exact."""
    with localcontext() as ctx:
        ctx.prec = 100
        yield


@dataclass(frozen=True)
class Item:
    item: str
    rev: str
    description: str
    uom: str
    make_buy: str
    unit_cost: Decimal


@dataclass(frozen=True)
class Line:
    parent: str
    child: str
    qty: Decimal
    uom: str
    find_no: str


@dataclass(frozen=True)
class Finding:
    code: str
    severity: str  # error, warning, or info
    key: str
    message: str


@dataclass
class Snapshot:
    items: dict
    lines: dict  # (parent, child) -> Line
    findings: list = dc_field(default_factory=list)
    path: str = ""


@dataclass(frozen=True)
class Change:
    code: str
    kind: str  # line, item, or multi
    key: tuple
    field: str
    old: object
    new: object


@dataclass(frozen=True)
class Attribution:
    item: str
    ext_old: Decimal
    ext_new: Decimal
    cost_old: Decimal
    cost_new: Decimal
    qty_effect: Decimal
    price_effect: Decimal

    @property
    def total(self):
        with precise():
            return self.qty_effect + self.price_effect


@dataclass
class Rollup:
    top: str
    old_cost: Decimal
    new_cost: Decimal
    rows: list

    @property
    def delta(self):
        with precise():
            return self.new_cost - self.old_cost


@dataclass
class CompareResult:
    old: Snapshot
    new: Snapshot
    tops: list
    single: list
    multi: dict  # top -> list of Change
    rollups: list

    @property
    def change_count(self):
        return len(self.single) + sum(len(v) for v in self.multi.values())


# Print helpers. Rounding happens here and nowhere else.
_COST_STEP = Decimal("0.0001")
_QTY_STEP = Decimal("0.000001")


def _round(value, step):
    with precise():
        return value.quantize(step, rounding=ROUND_HALF_UP) + Decimal(0)  # +0 removes -0


def fmt_cost(value):
    """Cost with 4 places, ROUND_HALF_UP."""
    return format(_round(value, _COST_STEP), "f")


def fmt_qty(value):
    """Quantity with up to 6 places, ROUND_HALF_UP, no trailing zeros."""
    text = format(_round(value, _QTY_STEP), "f")
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    return text


def fmt_signed_cost(value):
    text = fmt_cost(value)
    return text if text.startswith("-") else "+" + text


def fmt_signed_qty(value):
    text = fmt_qty(value)
    return text if text.startswith("-") else "+" + text
