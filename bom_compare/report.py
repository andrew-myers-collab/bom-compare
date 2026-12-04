"""Render results as text, CSV, JSON, or Markdown."""
import csv
import io
import json
from decimal import Decimal

from .model import fmt_cost, fmt_qty, fmt_signed_cost, fmt_signed_qty, precise

_COST_FIELDS = ("unit_cost",)


def key_text(change):
    if change.kind == "line":
        return " > ".join(change.key)
    if change.kind == "multi":
        return " / ".join(change.key)
    return change.key[0]


def fmt_value(field, value):
    """Format a change value at print time. None stays None."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return fmt_cost(value) if field in _COST_FIELDS else fmt_qty(value)


def _delta(change):
    return fmt_signed_qty(change.new - change.old)


def change_line(change):
    old = fmt_value(change.field, change.old)
    new = fmt_value(change.field, change.new)
    if old is None:
        detail = f"added {change.field} {new}"
    elif new is None:
        detail = f"removed {change.field} {old}"
    else:
        detail = f"{change.field} {old or '(none)'} -> {new or '(none)'}"
        if change.code == "M003":
            detail += f"  delta {_delta(change)}"
    return f"{change.code} {change.kind}  {key_text(change)}  {detail}"


def finding_line(finding):
    return f"{finding.code} {finding.severity:<7} {finding.key}  {finding.message}"


def change_dict(change):
    return {
        "code": change.code, "kind": change.kind, "key": key_text(change),
        "field": change.field,
        "old": fmt_value(change.field, change.old),
        "new": fmt_value(change.field, change.new),
    }


def finding_dict(finding):
    return {"code": finding.code, "severity": finding.severity,
            "key": finding.key, "message": finding.message}


# ---- check ----

def render_check(snap, fmt):
    if fmt == "json":
        data = {"snapshot": snap.path, "findings": [finding_dict(f) for f in snap.findings]}
        return json.dumps(data, indent=2) + "\n"
    lines = [finding_line(f) for f in snap.findings] or ["no findings"]
    return "\n".join(lines) + "\n"


# ---- compare ----

def _attr_table(rollup):
    head = ("item", "qty_effect", "price_effect", "total")
    body = [(r.item, fmt_signed_cost(r.qty_effect), fmt_signed_cost(r.price_effect),
             fmt_signed_cost(r.total)) for r in rollup.rows]
    return head, body


def _fixed_table(head, body):
    widths = [max(len(row[i]) for row in [head] + body) for i in range(len(head))]
    out = []
    for row in [head] + body:
        cells = [row[0].ljust(widths[0])] + [c.rjust(w) for c, w in zip(row[1:], widths[1:])]
        out.append("  ".join(cells).rstrip())
    return out


def _rollup_line(rollup):
    return (f"{rollup.top}  old {fmt_cost(rollup.old_cost)}  new {fmt_cost(rollup.new_cost)}"
            f"  delta {fmt_signed_cost(rollup.delta)}")


def render_compare(result, fmt, multi, rollup):
    return {"text": _text, "csv": _csv, "json": _json, "md": _md}[fmt](result, multi, rollup)


def _text(result, multi, rollup):
    out = []
    for snap in (result.old, result.new):
        out.append(f"== structure findings: {snap.path} ==")
        out.extend(finding_line(f) for f in snap.findings)
        if not snap.findings:
            out.append("(none)")
    out.append("== single-level changes ==")
    out.extend(change_line(c) for c in result.single)
    if not result.single:
        out.append("(none)")
    if multi:
        for top in result.tops:
            out.append(f"== multi-level changes: top {top} ==")
            out.extend(change_line(c) for c in result.multi[top])
            if not result.multi[top]:
                out.append("(none)")
    if rollup:
        for roll in result.rollups:
            out.append(f"== roll-up: top {roll.top} ==")
            out.append(_rollup_line(roll))
            head, body = _attr_table(roll)
            if body:
                total = ("sum", fmt_signed_cost(sum_effect(roll, "qty_effect")),
                         fmt_signed_cost(sum_effect(roll, "price_effect")),
                         fmt_signed_cost(roll.delta))
                out.extend(_fixed_table(head, body + [total]))
            else:
                out.append("(no cost effect)")
    out.append(f"changes: {result.change_count}")
    return "\n".join(out) + "\n"


def sum_effect(roll, name):
    with precise():
        return sum((getattr(r, name) for r in roll.rows), Decimal(0))


def _all_changes(result, multi):
    changes = list(result.single)
    if multi:
        for top in result.tops:
            changes.extend(result.multi[top])
    return changes


def _csv(result, multi, rollup):
    buf = io.StringIO()
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(["code", "kind", "key", "field", "old", "new"])
    for c in _all_changes(result, multi):
        d = change_dict(c)
        writer.writerow([d["code"], d["kind"], d["key"], d["field"], d["old"] or "", d["new"] or ""])
    if rollup:
        buf.write("\n")
        writer.writerow(["top", "old_cost", "new_cost", "delta"])
        for roll in result.rollups:
            writer.writerow([roll.top, fmt_cost(roll.old_cost), fmt_cost(roll.new_cost),
                             fmt_signed_cost(roll.delta)])
        buf.write("\n")
        writer.writerow(["top", "item", "qty_effect", "price_effect", "total"])
        for roll in result.rollups:
            for r in roll.rows:
                writer.writerow([roll.top, r.item, fmt_signed_cost(r.qty_effect),
                                 fmt_signed_cost(r.price_effect), fmt_signed_cost(r.total)])
    return buf.getvalue()


def _json(result, multi, rollup):
    data = {
        "old": result.old.path,
        "new": result.new.path,
        "findings": {
            "old": [finding_dict(f) for f in result.old.findings],
            "new": [finding_dict(f) for f in result.new.findings],
        },
        "changes": [change_dict(c) for c in result.single],
    }
    if multi:
        data["multi"] = {t: [change_dict(c) for c in result.multi[t]] for t in result.tops}
    if rollup:
        data["rollup"] = [{
            "top": roll.top,
            "old_cost": fmt_cost(roll.old_cost),
            "new_cost": fmt_cost(roll.new_cost),
            "delta": fmt_signed_cost(roll.delta),
            "items": [{"item": r.item, "qty_effect": fmt_signed_cost(r.qty_effect),
                       "price_effect": fmt_signed_cost(r.price_effect),
                       "total": fmt_signed_cost(r.total)} for r in roll.rows],
        } for roll in result.rollups]
    data["change_count"] = result.change_count
    return json.dumps(data, indent=2) + "\n"


def _md_table(head, body):
    out = ["| " + " | ".join(head) + " |", "|" + "|".join("---" for _ in head) + "|"]
    out.extend("| " + " | ".join(row) + " |" for row in body)
    return out


def _md(result, multi, rollup):
    out = ["# BOM compare", "", f"Old: `{result.old.path}`  ", f"New: `{result.new.path}`", ""]
    for label, snap in (("old", result.old), ("new", result.new)):
        out.append(f"## Structure findings ({label})")
        out.append("")
        if snap.findings:
            out.extend(_md_table(["code", "severity", "key", "message"],
                                 [[f.code, f.severity, f.key, f.message] for f in snap.findings]))
        else:
            out.append("None.")
        out.append("")
    out.append("## Single-level changes")
    out.append("")
    rows = lambda cs: [[d["code"], d["kind"], d["key"], d["field"], d["old"] or "", d["new"] or ""]
                       for d in map(change_dict, cs)]
    head = ["code", "kind", "key", "field", "old", "new"]
    out.extend(_md_table(head, rows(result.single)) if result.single else ["None."])
    out.append("")
    if multi:
        for top in result.tops:
            out.extend([f"## Multi-level changes: top {top}", ""])
            out.extend(_md_table(head, rows(result.multi[top])) if result.multi[top] else ["None."])
            out.append("")
    if rollup:
        for roll in result.rollups:
            out.extend([f"## Roll-up: top {roll.top}", "", f"`{_rollup_line(roll)}`", ""])
            h, body = _attr_table(roll)
            if body:
                out.extend(_md_table(list(h), [list(r) for r in body]))
                out.append("")
    out.append(f"Changes: {result.change_count}")
    return "\n".join(out) + "\n"


# ---- where-used and explode ----

def render_where_used(snap, used, fmt):
    if fmt == "json":
        data = {
            "item": used.item, "snapshot": snap.path,
            "paths": [{"text": p.text, "items": list(p.items),
                       "qtys": [fmt_qty(q) for q in p.qtys]} for p in used.paths],
            "extended_qty": {root: fmt_qty(q) for root, q in used.ext.items()},
        }
        return json.dumps(data, indent=2) + "\n"
    out = [f"where-used {used.item} in {snap.path}"]
    out.extend(p.text for p in used.paths)
    if not used.paths:
        out.append("(no parent paths)")
    else:
        out.append("extended qty per root:")
        out.extend(f"{root}  {fmt_qty(q)}" for root, q in used.ext.items())
    return "\n".join(out) + "\n"


def render_explode(snap, rows, fmt):
    table = []
    for level, name, qty, ext in rows:
        item = snap.items[name]
        table.append([str(level), name, item.rev, fmt_qty(qty), fmt_qty(ext),
                      item.uom, item.description])
    head = ["level", "item", "rev", "qty", "ext_qty", "uom", "description"]
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf, lineterminator="\n")
        writer.writerow(head)
        writer.writerows(table)
        return buf.getvalue()
    shown = [[r[0], "  " * int(r[0]) + r[1]] + r[2:] for r in table]
    widths = [max(len(row[i]) for row in [head] + shown) for i in range(len(head))]
    out = []
    for row in [head] + shown:
        out.append("  ".join(c.ljust(w) for c, w in zip(row, widths)).rstrip())
    return "\n".join(out) + "\n"
