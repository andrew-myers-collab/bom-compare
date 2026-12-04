"""Read a snapshot folder (items.csv and bom.csv)."""
import csv
from decimal import Decimal, InvalidOperation
from pathlib import Path

from . import checks
from .model import Finding, Item, Line, LoadError, Snapshot, precise

ITEM_COLUMNS = ("item", "rev", "description", "uom", "make_buy", "unit_cost")
BOM_COLUMNS = ("parent", "child", "qty", "uom")


def parse_decimal(text):
    """Return an exact Decimal, or None when the text is not a finite number."""
    if "_" in text:
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _read(path, required):
    """Return a list of (row number, dict). Values are trimmed text."""
    shown = Path(path).as_posix()
    try:
        with open(path, encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            names = [(n or "").strip() for n in (reader.fieldnames or [])]
            reader.fieldnames = names
            missing = [c for c in required if c not in names]
            if missing:
                raise LoadError(f"{shown}: missing column " + ", ".join(missing))
            rows = []
            for number, raw in enumerate(reader, start=2):
                row = {k: (v or "").strip() for k, v in raw.items()
                       if k is not None and not isinstance(v, list)}
                if any(row.values()):
                    rows.append((number, row))
            return rows
    except OSError as err:
        raise LoadError(f"{shown}: cannot read file ({err.strerror})") from err
    except (UnicodeDecodeError, csv.Error) as err:
        raise LoadError(f"{shown}: cannot parse file ({err})") from err


def _load_items(path):
    items = {}
    shown = Path(path).as_posix()
    for number, row in _read(path, ITEM_COLUMNS):
        name = row["item"]
        if not name:
            raise LoadError(f"{shown} row {number}: empty item")
        if name in items:
            raise LoadError(f"{shown} row {number}: duplicate item {name}")
        cost = parse_decimal(row["unit_cost"])
        if cost is None or cost < 0:
            raise LoadError(f"{shown} row {number}: unit_cost for {name} is not a decimal >= 0")
        make_buy = row["make_buy"].lower()
        if make_buy not in ("make", "buy"):
            raise LoadError(f"{shown} row {number}: make_buy for {name} must be make or buy")
        items[name] = Item(name, row["rev"], row["description"], row["uom"], make_buy, cost)
    return items


def load_snapshot(path):
    base = Path(path)
    items = _load_items(base / "items.csv")
    findings = []
    groups = {}  # (parent, child) -> list of (qty, uom, find_no)
    for number, row in _read(base / "bom.csv", BOM_COLUMNS):
        parent, child = row["parent"], row["child"]
        key = f"{parent} > {child}"
        usable = True
        absent = [n for n in (parent, child) if n not in items]
        if absent:
            findings.append(Finding("B021", "error", key,
                                    f"not in items.csv: {', '.join(absent)} (row {number})"))
            usable = False
        qty = parse_decimal(row["qty"])
        if qty is None or qty <= 0:
            findings.append(Finding("B022", "error", key,
                                    f"qty '{row['qty']}' is not a decimal above 0 (row {number})"))
            usable = False
        if usable:
            groups.setdefault((parent, child), []).append((qty, row["uom"], row.get("find_no", "")))
    lines = {}
    for key, entries in groups.items():
        if len(entries) > 1:
            findings.append(Finding("B023", "warning", f"{key[0]} > {key[1]}",
                                    f"{len(entries)} lines with the same parent and child; qty summed"))
        with precise():
            total = sum((e[0] for e in entries), Decimal(0))
        finds = ";".join(e[2] for e in entries if e[2])
        lines[key] = Line(key[0], key[1], total, entries[0][1], finds)
    snap = Snapshot(items, lines, findings, Path(path).as_posix())
    checks.run(snap)
    return snap
