"""Multi-level compare (M codes) and cost roll-up with attribution."""
from decimal import Decimal

from .graph import extended_qty
from .model import Attribution, Change, Rollup, precise


def structure_ext(snap, top):
    """Extended quantities under top, or an empty dict when top is not in the snapshot."""
    if top not in snap.items:
        return {}
    return extended_qty(snap, top)


def structure_cost(snap, ext):
    with precise():
        return sum((q * snap.items[i].unit_cost for i, q in ext.items()), Decimal(0))


def multi_changes(old, new, top):
    a, b = structure_ext(old, top), structure_ext(new, top)
    changes = []
    for name in sorted(set(a) | set(b)):
        key = (top, name)
        if name not in a:
            changes.append(Change("M001", "multi", key, "ext_qty", None, b[name]))
        elif name not in b:
            changes.append(Change("M002", "multi", key, "ext_qty", a[name], None))
        elif a[name] != b[name]:
            changes.append(Change("M003", "multi", key, "ext_qty", a[name], b[name]))
    changes.sort(key=lambda c: (c.code, c.key))
    return changes


def rollup(old, new, top):
    a, b = structure_ext(old, top), structure_ext(new, top)
    rows = []
    with precise():
        for name in set(a) | set(b):
            ext_old, ext_new = a.get(name, Decimal(0)), b.get(name, Decimal(0))
            cost_old = old.items[name].unit_cost if name in a else Decimal(0)
            cost_new = new.items[name].unit_cost if name in b else Decimal(0)
            qty_effect = (ext_new - ext_old) * cost_old
            price_effect = ext_new * (cost_new - cost_old)
            if qty_effect or price_effect:
                rows.append(Attribution(name, ext_old, ext_new, cost_old, cost_new,
                                        qty_effect, price_effect))
        rows.sort(key=lambda r: (-abs(r.total), r.item))
    return Rollup(top, structure_cost(old, a), structure_cost(new, b), rows)
