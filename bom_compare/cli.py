"""Command line entry for bom_compare."""
import argparse
import sys
from pathlib import Path

from . import diff, graph, report, rollup
from .load import load_snapshot
from .model import BomError, CompareResult, CycleError, UnknownItem


def _emit(text, out):
    if out:
        Path(out).write_text(text, encoding="utf-8", newline="\n")
    else:
        sys.stdout.write(text)


def _cmd_check(args):
    snap = load_snapshot(args.snap)
    _emit(report.render_check(snap, args.format), None)
    return 1 if any(f.severity == "error" for f in snap.findings) else 0


def _require_acyclic(snap):
    cycles = graph.snapshot_cycles(snap)
    if cycles:
        names = "; ".join(graph.cycle_text(c) for c in cycles)
        raise CycleError(f"{snap.path} has a cycle: {names}")


def _cmd_compare(args):
    old, new = load_snapshot(args.old), load_snapshot(args.new)
    deep = args.multi or args.rollup
    if deep:
        _require_acyclic(old)
        _require_acyclic(new)
    tops = [args.top] if args.top else graph.roots(new)
    if args.top and args.top not in old.items and args.top not in new.items:
        raise UnknownItem(f"unknown item {args.top} in both snapshots")
    multi = {t: rollup.multi_changes(old, new, t) for t in tops} if args.multi else {}
    rolls = [rollup.rollup(old, new, t) for t in tops] if args.rollup else []
    result = CompareResult(old, new, tops, diff.single_level(old, new), multi, rolls)
    _emit(report.render_compare(result, args.format, args.multi, args.rollup), args.out)
    return 1 if result.change_count else 0


def _cmd_where_used(args):
    snap = load_snapshot(args.snap)
    _emit(report.render_where_used(snap, graph.where_used(snap, args.item), args.format), None)
    return 0


def _cmd_explode(args):
    snap = load_snapshot(args.snap)
    _emit(report.render_explode(snap, graph.explode(snap, args.top), args.format), None)
    return 0


def build_parser():
    parser = argparse.ArgumentParser(prog="bom_compare",
                                     description="Compare two BOM snapshots.")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("check", help="find structure problems in one snapshot")
    p.add_argument("snap")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.set_defaults(func=_cmd_check)

    p = sub.add_parser("compare", help="compare two snapshots")
    p.add_argument("old")
    p.add_argument("new")
    p.add_argument("--top")
    p.add_argument("--multi", action="store_true")
    p.add_argument("--rollup", action="store_true")
    p.add_argument("--format", choices=["text", "csv", "json", "md"], default="text")
    p.add_argument("--out")
    p.set_defaults(func=_cmd_compare)

    p = sub.add_parser("where-used", help="list the paths from an item up to the roots")
    p.add_argument("item")
    p.add_argument("snap")
    p.add_argument("--format", choices=["text", "json"], default="text")
    p.set_defaults(func=_cmd_where_used)

    p = sub.add_parser("explode", help="print the indented BOM of a top item")
    p.add_argument("snap")
    p.add_argument("--top", required=True)
    p.add_argument("--format", choices=["text", "csv"], default="text")
    p.set_defaults(func=_cmd_explode)
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except BomError as err:
        print(f"error: {err}", file=sys.stderr)
        return 2
