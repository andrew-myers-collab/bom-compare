import json
import re
from decimal import Decimal

from bom_compare import diff, graph, report, rollup
from bom_compare.load import load_snapshot
from tests.helpers import ROOT, SAMPLES, TmpCase
from tools.gen_samples import generate

A, B, CYC = SAMPLES / "rev_a", SAMPLES / "rev_b", SAMPLES / "cycle"

EXPECTED_CHANGES = [
    "C001 line  DEMO-2002 > DEMO-3007  added qty 4",
    "C001 line  DEMO-2003 > DEMO-3009  added qty 3",
    "C002 line  DEMO-2001 > DEMO-3004  removed qty 2",
    "C003 line  DEMO-2001 > DEMO-3001  qty 4 -> 6",
    "C005 line  DEMO-2003 > DEMO-3002  find_no 20 -> 30",
    "C010 item  DEMO-3003  rev B -> C",
    "C011 item  DEMO-2002  description Demo bracket -> Demo bracket Mk2",
    "C012 item  DEMO-3006  unit_cost 1.2500 -> 1.4000",
]
EXPECTED_MULTI = [
    "M001 multi  DEMO-1000 / DEMO-3007  added ext_qty 8",
    "M001 multi  DEMO-1000 / DEMO-3009  added ext_qty 3",
    "M003 multi  DEMO-1000 / DEMO-3001  ext_qty 8 -> 10  delta +2",
    "M003 multi  DEMO-1000 / DEMO-3004  ext_qty 8 -> 6  delta -2",
]


class CliTests(TmpCase):
    def test_exit_0_for_same_snapshot(self):
        code, out, _ = self.run_cli("compare", A, A, "--multi", "--rollup")
        self.assertEqual(code, 0)
        self.assertIn("changes: 0", out)

    def test_exit_1_for_changes(self):
        code, out, _ = self.run_cli("compare", A, B, "--multi", "--rollup")
        self.assertEqual(code, 1)
        self.assertIn("changes: 12", out)

    def test_exit_2_for_rollup_with_cycle(self):
        code, _, err = self.run_cli("compare", A, CYC, "--rollup")
        self.assertEqual(code, 2)
        self.assertIn("DEMO-2001 > DEMO-2005 > DEMO-2001", err)
        self.assertEqual(self.run_cli("compare", A, CYC, "--multi")[0], 2)

    def test_cycle_sample_has_both_b020(self):
        code, out, _ = self.run_cli("check", CYC)
        self.assertEqual(code, 1)
        self.assertIn("DEMO-2001 > DEMO-2005 > DEMO-2001", out)
        self.assertIn("DEMO-3008 > DEMO-3008", out)

    def test_check_warnings_do_not_fail(self):
        code, out, _ = self.run_cli("check", B)
        self.assertEqual(code, 0)
        self.assertEqual(sorted(re.findall(r"^B\d+", out, re.M)), ["B024", "B027"])
        self.assertEqual(self.run_cli("check", A)[0], 0)

    def test_demo_changes(self):
        old, new = load_snapshot(A), load_snapshot(B)
        self.assertEqual([report.change_line(c) for c in diff.single_level(old, new)],
                         EXPECTED_CHANGES)
        self.assertEqual([report.change_line(c) for c in rollup.multi_changes(old, new, "DEMO-1000")],
                         EXPECTED_MULTI)
        self.assertEqual(old.findings, [])
        self.assertEqual([f.code for f in new.findings], ["B024", "B027"])
        self.assertEqual(graph.roots(new), ["DEMO-1000"])

    def test_demo_rollup(self):
        old, new = load_snapshot(A), load_snapshot(B)
        result = rollup.rollup(old, new, "DEMO-1000")
        self.assertEqual(result.old_cost, Decimal("59.81"))
        self.assertEqual(result.new_cost, Decimal("67.77"))
        self.assertEqual(result.delta, Decimal("7.96"))
        self.assertEqual(sum((r.total for r in result.rows), Decimal(0)), result.delta)
        self.assertEqual([(r.item, r.total) for r in result.rows], [
            ("DEMO-3007", Decimal("7.2")), ("DEMO-3004", Decimal("-1.5")),
            ("DEMO-3006", Decimal("1.5")), ("DEMO-3009", Decimal("0.6")),
            ("DEMO-3001", Decimal("0.16"))])

    def test_generator_deterministic(self):
        one, two = self.tmpdir(), self.tmpdir()
        generate(one)
        generate(two)
        for path in sorted(one.rglob("*.csv")):
            other = two / path.relative_to(one)
            self.assertEqual(path.read_text(encoding="utf-8"), other.read_text(encoding="utf-8"))
            committed = SAMPLES / path.relative_to(one)
            self.assertEqual(path.read_text(encoding="utf-8"), committed.read_text(encoding="utf-8"))

    def test_output_formats(self):
        code, out, _ = self.run_cli("compare", A, B, "--multi", "--rollup", "--format", "json")
        data = json.loads(out)
        self.assertEqual((code, data["change_count"], data["rollup"][0]["delta"]), (1, 12, "+7.9600"))
        _, out, _ = self.run_cli("compare", A, B, "--format", "csv")
        self.assertEqual(out.splitlines()[0], "code,kind,key,field,old,new")
        self.assertEqual(len(out.splitlines()), 9)
        _, out, _ = self.run_cli("compare", A, B, "--rollup", "--format", "md")
        self.assertIn("| code | kind | key | field | old | new |", out)
        self.assertIn("delta +7.9600", out)

    def test_out_file_and_top(self):
        target = self.tmpdir() / "diff.txt"
        code, out, _ = self.run_cli("compare", A, B, "--top", "DEMO-2002", "--multi", "--out", target)
        self.assertEqual((code, out), (1, ""))
        text = target.read_text(encoding="utf-8")
        self.assertIn("top DEMO-2002", text)
        self.assertEqual(self.run_cli("compare", A, B, "--top", "NOPE")[0], 2)

    def test_where_used_and_explode(self):
        code, out, _ = self.run_cli("where-used", "DEMO-3001", B)
        self.assertEqual(code, 0)
        self.assertIn("DEMO-3001 <(6) DEMO-2001 <(1) DEMO-1000", out)
        self.assertIn("DEMO-1000  10", out)
        code, out, _ = self.run_cli("explode", B, "--top", "DEMO-1000", "--format", "csv")
        self.assertEqual(code, 0)
        self.assertEqual(out.splitlines()[0], "level,item,rev,qty,ext_qty,uom,description")

    def test_no_float_in_package(self):
        needle = "float" + "("
        for path in (ROOT / "bom_compare").glob("*.py"):
            self.assertNotIn(needle, path.read_text(encoding="utf-8"), path.name)
