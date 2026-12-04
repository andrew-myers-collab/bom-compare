"""Graph work: cycles, topological order, explosion, where-used."""
import heapq
from dataclasses import dataclass
from decimal import Decimal

from .model import BomError, CycleError, UnknownItem, fmt_qty, precise

MAX_DEPTH = 50
_GRAY, _BLACK = 1, 2


def children_map(snap):
    kids = {}
    for parent, child in snap.lines:
        kids.setdefault(parent, []).append(child)
    for names in kids.values():
        names.sort()
    return kids


def parents_map(snap):
    par = {}
    for parent, child in snap.lines:
        par.setdefault(child, []).append(parent)
    for names in par.values():
        names.sort()
    return par


def roots(snap):
    """Items that are a parent and never a child."""
    parents = {p for p, _ in snap.lines}
    children = {c for _, c in snap.lines}
    return sorted(parents - children)


def _rotate(cycle):
    start = cycle.index(min(cycle))
    return tuple(cycle[start:] + cycle[:start])


def find_cycles(nodes, kids):
    """Iterative DFS with white, gray, black marks. Returns sorted cycle tuples."""
    color = {}
    found = set()
    for start in sorted(nodes):
        if start in color:
            continue
        color[start] = _GRAY
        stack = [start]
        iters = [iter(kids.get(start, ()))]
        while stack:
            for child in iters[-1]:
                mark = color.get(child)
                if mark is None:
                    color[child] = _GRAY
                    stack.append(child)
                    iters.append(iter(kids.get(child, ())))
                    break
                if mark == _GRAY:
                    found.add(_rotate(stack[stack.index(child):]))
            else:
                color[stack.pop()] = _BLACK
                iters.pop()
    return sorted(found)


def cycle_text(cycle):
    return " > ".join(cycle + (cycle[0],))


def snapshot_cycles(snap):
    return find_cycles(snap.items.keys(), children_map(snap))


def reachable(kids, top):
    seen = {top}
    todo = [top]
    while todo:
        node = todo.pop()
        for child in kids.get(node, ()):
            if child not in seen:
                seen.add(child)
                todo.append(child)
    return seen


def topo_order(nodes, kids):
    """Kahn order, ties broken by item ID. Raises CycleError on a cycle."""
    indeg = {n: 0 for n in nodes}
    for node in nodes:
        for child in kids.get(node, ()):
            indeg[child] += 1
    heap = [n for n, d in indeg.items() if d == 0]
    heapq.heapify(heap)
    order = []
    while heap:
        node = heapq.heappop(heap)
        order.append(node)
        for child in kids.get(node, ()):
            indeg[child] -= 1
            if indeg[child] == 0:
                heapq.heappush(heap, child)
    if len(order) != len(indeg):
        cycles = find_cycles(nodes, kids)
        raise CycleError("cycle: " + "; ".join(cycle_text(c) for c in cycles))
    return order


def extended_qty(snap, top):
    """Extended quantity of every item under top. A shared part sums over all paths."""
    if top not in snap.items:
        raise UnknownItem(f"unknown item {top} in {snap.path}")
    kids = children_map(snap)
    order = topo_order(reachable(kids, top), kids)
    ext = {n: Decimal(0) for n in order}
    ext[top] = Decimal(1)
    with precise():
        for node in order:
            for child in kids.get(node, ()):
                ext[child] += ext[node] * snap.lines[(node, child)].qty
    return ext


def _find_key(line):
    text = line.find_no
    return (0, int(text), text, line.child) if text.isdigit() else (1, 0, text, line.child)


def explode(snap, top):
    """Indented BOM rows (level, item, qty per parent, extended qty on that path)."""
    extended_qty(snap, top)  # raises on unknown item or cycle
    kids = {}
    for (parent, _), line in snap.lines.items():
        kids.setdefault(parent, []).append(line)
    for lines in kids.values():
        lines.sort(key=_find_key)
    rows = []
    stack = [(top, 0, Decimal(1), Decimal(1))]
    with precise():
        while stack:
            item, level, qty, ext = stack.pop()
            rows.append((level, item, qty, ext))
            for line in reversed(kids.get(item, ())):
                stack.append((line.child, level + 1, line.qty, ext * line.qty))
    return rows


@dataclass(frozen=True)
class UsePath:
    items: tuple  # from the item up to a root
    qtys: tuple  # line qty on each step
    text: str


@dataclass
class WhereUsed:
    item: str
    paths: list
    ext: dict  # root -> extended qty of the item


def path_text(items, qtys):
    parts = [items[0]]
    for qty, name in zip(qtys, items[1:]):
        parts.append(f"<({fmt_qty(qty)}) {name}")
    return " ".join(parts)


def where_used(snap, item):
    if item not in snap.items:
        raise UnknownItem(f"unknown item {item} in {snap.path}")
    par = parents_map(snap)
    paths = []

    def up(items, qtys):
        if len(items) > MAX_DEPTH:
            raise BomError(f"where-used path deeper than {MAX_DEPTH} levels")
        node = items[-1]
        if not par.get(node):
            if len(items) > 1:
                paths.append(UsePath(items, qtys, path_text(items, qtys)))
            return
        for parent in par[node]:
            if parent not in items:  # skip a cycle edge
                up(items + (parent,), qtys + (snap.lines[(parent, node)].qty,))

    up((item,), ())
    paths.sort(key=lambda p: p.text)
    ext = {}
    with precise():
        for path in paths:
            product = Decimal(1)
            for qty in path.qtys:
                product *= qty
            ext[path.items[-1]] = ext.get(path.items[-1], Decimal(0)) + product
    return WhereUsed(item, paths, dict(sorted(ext.items())))
