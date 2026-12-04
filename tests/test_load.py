from decimal import Decimal

from bom_compare.load import load_snapshot
from bom_compare.model import LoadError
from tests.helpers import BOM_HEADER, ITEM_HEADER, TmpCase, item, line, write_csv


class LoadTests(TmpCase):
    def test_missing_column_exits_2_with_names(self):
        header = [h for h in ITEM_HEADER if h != "unit_cost"]
        folder = self.snap_dir([], [], item_header=header)
        with self.assertRaises(LoadError) as ctx:
            load_snapshot(folder)
        self.assertIn("items.csv", str(ctx.exception))
        self.assertIn("unit_cost", str(ctx.exception))
        code, _, err = self.run_cli("check", folder)
        self.assertEqual(code, 2)
        self.assertIn("unit_cost", err)

    def test_byte_order_mark_removed(self):
        snap = self.snap([item("A", "make"), item("B")], [line("A", "B")], bom=True)
        self.assertIn("A", snap.items)
        self.assertEqual(list(snap.lines), [("A", "B")])

    def test_decimal_read_exact(self):
        snap = self.snap([item("A", cost="0.1"), item("B", cost="0.2")], [])
        total = snap.items["A"].unit_cost + snap.items["B"].unit_cost
        self.assertEqual(total, Decimal("0.3"))
        self.assertIsInstance(snap.items["A"].unit_cost, Decimal)

    def test_bad_qty_gives_b022(self):
        items = [item("A", "make"), item("B"), item("C"), item("D")]
        lines = [line("A", "B", "abc"), line("A", "C", "0"), line("A", "D", "-1")]
        snap = self.snap(items, lines)
        codes = [f.code for f in snap.findings if f.severity == "error"]
        self.assertEqual(codes.count("B022"), 3)
        self.assertEqual(snap.lines, {})

    def test_duplicate_lines_summed_b023(self):
        items = [item("A", "make"), item("B")]
        snap = self.snap(items, [line("A", "B", "2", find="10"), line("A", "B", "3", find="20")])
        self.assertEqual(snap.lines[("A", "B")].qty, Decimal("5"))
        self.assertEqual(snap.lines[("A", "B")].find_no, "10;20")
        found = [f for f in snap.findings if f.code == "B023"]
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0].severity, "warning")

    def test_extra_columns_ignored(self):
        folder = self.tmpdir()
        write_csv(folder / "items.csv", ITEM_HEADER + ["notes"],
                  [item("A", "make") + ["x"], item("B") + ["y"]])
        write_csv(folder / "bom.csv", BOM_HEADER + ["extra"], [line("A", "B") + ["z"]])
        snap = load_snapshot(folder)
        self.assertEqual(len(snap.lines), 1)

    def test_missing_file_exits_2(self):
        code, _, err = self.run_cli("check", self.tmpdir())
        self.assertEqual(code, 2)
        self.assertIn("items.csv", err)

    def test_bad_unit_cost_is_load_error(self):
        folder = self.snap_dir([item("A", cost="free")], [])
        with self.assertRaises(LoadError):
            load_snapshot(folder)

    def test_case_sensitive_ids(self):
        snap = self.snap([item("a", "make"), item("A")], [line("a", "A")])
        self.assertEqual(sorted(snap.items), ["A", "a"])
