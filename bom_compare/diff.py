"""Single-level compare: line codes C001 to C005, item codes C010 to C014."""
from .model import Change

_ITEM_CODES = (
    ("C010", "rev"),
    ("C011", "description"),
    ("C012", "unit_cost"),
    ("C013", "make_buy"),
    ("C014", "uom"),
)


def single_level(old, new):
    changes = []
    for key in sorted(set(old.lines) | set(new.lines)):
        a, b = old.lines.get(key), new.lines.get(key)
        if a is None:
            changes.append(Change("C001", "line", key, "qty", None, b.qty))
        elif b is None:
            changes.append(Change("C002", "line", key, "qty", a.qty, None))
        else:
            if a.qty != b.qty:
                changes.append(Change("C003", "line", key, "qty", a.qty, b.qty))
            if a.uom != b.uom:
                changes.append(Change("C004", "line", key, "uom", a.uom, b.uom))
            if a.find_no != b.find_no:
                changes.append(Change("C005", "line", key, "find_no", a.find_no, b.find_no))
    on_line = {n for snap in (old, new) for key in snap.lines for n in key}
    for name in sorted(on_line):
        a, b = old.items.get(name), new.items.get(name)
        if a is None or b is None:
            continue
        for code, field in _ITEM_CODES:
            if getattr(a, field) != getattr(b, field):
                changes.append(Change(code, "item", (name,), field,
                                      getattr(a, field), getattr(b, field)))
    changes.sort(key=lambda c: (c.code, c.key))
    return changes
