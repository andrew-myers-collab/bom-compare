"""Shared test helpers."""
import csv
import io
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from bom_compare.cli import main
from bom_compare.load import load_snapshot

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
ITEM_HEADER = ["item", "rev", "description", "uom", "make_buy", "unit_cost"]
BOM_HEADER = ["parent", "child", "qty", "uom", "find_no"]


def item(name, mb="buy", cost="1", rev="A", uom="EA", desc=None):
    return [name, rev, desc or "Demo " + name, uom, mb, cost]


def line(parent, child, qty="1", uom="EA", find=""):
    return [parent, child, qty, uom, find]


def write_csv(path, header, rows, bom=False):
    encoding = "utf-8-sig" if bom else "utf-8"
    with open(path, "w", encoding=encoding, newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


class TmpCase(unittest.TestCase):
    def tmpdir(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        return Path(tmp.name)

    def snap_dir(self, items, lines, **kw):
        folder = self.tmpdir()
        write_csv(folder / "items.csv", kw.get("item_header", ITEM_HEADER), items, kw.get("bom", False))
        write_csv(folder / "bom.csv", kw.get("bom_header", BOM_HEADER), lines)
        return folder

    def snap(self, items, lines, **kw):
        return load_snapshot(self.snap_dir(items, lines, **kw))

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()
