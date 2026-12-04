from decimal import Decimal

from bom_compare.model import fmt_cost
from bom_compare.rollup import multi_changes, rollup
from tests.helpers import TmpCase, item, line


class RollupTests(TmpCase):
    def test_single_level_cost(self):
        snap = self.snap([item("A", "make", "1"), item("B", cost="2")], [line("A", "B", "3")])
        result = rollup(snap, snap, "A")
        self.assertEqual(result.old_cost, Decimal(7))  # 1 + 3*2
        self.assertEqual(result.delta, Decimal(0))

    def test_make_item_own_cost_added_once(self):
        items = [item("T", "make", "5"), item("A", "make", "2"), item("B", cost="1")]
        snap = self.snap(items, [line("T", "A", "2"), line("A", "B", "3")])
        # T 5 + A 2*2 + B 6*1 = 15
        self.assertEqual(rollup(snap, snap, "T").new_cost, Decimal(15))

    def shared_pair(self):
        items = [item("T", "make"), item("A", "make"), item("B", "make"), item("S", cost="1")]
        old = self.snap(items, [line("T", "A", "2"), line("T", "B", "3"),
                                line("A", "S", "4"), line("B", "S", "5")])
        new = self.snap(items, [line("T", "A", "2"), line("T", "B", "3"),
                                line("A", "S", "4"), line("B", "S", "6")])
        return old, new

    def test_m003_for_shared_part(self):
        old, new = self.shared_pair()
        changes = multi_changes(old, new, "T")
        self.assertEqual([(c.code, c.key[1], c.old, c.new) for c in changes],
                         [("M003", "S", Decimal(23), Decimal(26))])

    def test_attribution_sum_equals_delta_exactly(self):
        old_items = [item("T", "make", "0.1"), item("A", cost="0.07"), item("B", cost="0.333")]
        new_items = [item("T", "make", "0.1"), item("A", cost="0.0710"), item("B", cost="0.3335")]
        old = self.snap(old_items, [line("T", "A", "3"), line("T", "B", "0.1")])
        new = self.snap(new_items, [line("T", "A", "3.3"), line("T", "B", "0.25")])
        result = rollup(old, new, "T")
        self.assertEqual(sum((r.total for r in result.rows), Decimal(0)), result.delta)
        self.assertNotEqual(result.delta, 0)

    def test_item_only_in_new(self):
        items = [item("T", "make"), item("A", cost="2")]
        old = self.snap(items[:1] + [item("X")], [line("T", "X")])
        new = self.snap(items, [line("T", "A", "3")])
        result = rollup(old, new, "T")
        row = next(r for r in result.rows if r.item == "A")
        self.assertEqual((row.qty_effect, row.price_effect), (Decimal(0), Decimal(6)))
        self.assertEqual(sum((r.total for r in result.rows), Decimal(0)), result.delta)
        codes = sorted((c.code, c.key[1]) for c in multi_changes(old, new, "T"))
        self.assertEqual(codes, [("M001", "A"), ("M002", "X")])

    def test_rounding_only_at_print(self):
        items = [item("T", "make", "0"), item("A", cost="0.00005")]
        snap = self.snap(items, [line("T", "A", "3")])
        cost = rollup(snap, snap, "T").new_cost
        self.assertEqual(cost, Decimal("0.00015"))  # exact, not rounded
        self.assertEqual(fmt_cost(cost), "0.0002")  # ROUND_HALF_UP at print
