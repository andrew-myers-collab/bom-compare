"""Structure checks B020 and B024 to B027. The loader reports B021 to B023."""
from .graph import children_map, cycle_text, find_cycles
from .model import Finding


def check_structure(snap):
    findings = []
    kids = children_map(snap)
    for cycle in find_cycles(snap.items.keys(), kids):
        findings.append(Finding("B020", "error", cycle_text(cycle), "cycle"))
    on_line = set()
    for (parent, child), line in snap.lines.items():
        on_line.update((parent, child))
        item = snap.items[child]
        if line.uom != item.uom:
            findings.append(Finding(
                "B024", "warning", f"{parent} > {child}",
                f"line uom {line.uom} differs from item uom {item.uom}"))
    for name, item in snap.items.items():
        has_kids = name in kids
        if item.make_buy == "make" and not has_kids:
            findings.append(Finding("B025", "warning", name, "make item has no child lines"))
        if item.make_buy == "buy" and has_kids:
            findings.append(Finding("B026", "warning", name, "buy item has child lines"))
        if name not in on_line:
            findings.append(Finding("B027", "info", name, "item is on no BOM line"))
    return findings


def run(snap):
    """Add the structure findings to the snapshot and sort them."""
    snap.findings.extend(check_structure(snap))
    snap.findings.sort(key=lambda f: (f.code, f.key))
