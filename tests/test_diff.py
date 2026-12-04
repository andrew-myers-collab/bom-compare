from bom_compare.diff import single_level
from tests.helpers import TmpCase, item, line


class DiffTests(TmpCase):
    def codes(self, old_items, old_lines, new_items, new_lines):
        old = self.snap(old_items, old_lines)
        new = self.snap(new_items, new_lines)
        return [(c.code, c.key) for c in single_level(old, new)]

    def base(self):
        return [item("A", "make"), item("B"), item("C")]

    def test_c001_line_added(self):
        got = self.codes(self.base(), [line("A", "B")], self.base(), [line("A", "B"), line("A", "C")])
        self.assertEqual(got, [("C001", ("A", "C"))])

    def test_c002_line_removed(self):
        got = self.codes(self.base(), [line("A", "B"), line("A", "C")], self.base(), [line("A", "B")])
        self.assertEqual(got, [("C002", ("A", "C"))])

    def test_c003_qty_changed(self):
        got = self.codes(self.base(), [line("A", "B", "1")], self.base(), [line("A", "B", "2")])
        self.assertEqual(got, [("C003", ("A", "B"))])

    def test_c003_equal_value_other_text_is_no_change(self):
        got = self.codes(self.base(), [line("A", "B", "1")], self.base(), [line("A", "B", "1.00")])
        self.assertEqual(got, [])

    def test_c004_line_uom_changed(self):
        got = self.codes(self.base(), [line("A", "B", uom="EA")], self.base(), [line("A", "B", uom="FT")])
        self.assertEqual(got, [("C004", ("A", "B"))])

    def test_c005_find_no_changed(self):
        got = self.codes(self.base(), [line("A", "B", find="10")], self.base(), [line("A", "B", find="20")])
        self.assertEqual(got, [("C005", ("A", "B"))])

    def item_case(self, **kw):
        new_items = [item("A", "make"), item("B", **kw), item("C")]
        return self.codes(self.base(), [line("A", "B")], new_items, [line("A", "B")])

    def test_c010_rev_changed(self):
        self.assertEqual(self.item_case(rev="B"), [("C010", ("B",))])

    def test_c011_description_changed(self):
        self.assertEqual(self.item_case(desc="New text"), [("C011", ("B",))])

    def test_c012_unit_cost_changed(self):
        self.assertEqual(self.item_case(cost="2"), [("C012", ("B",))])

    def test_c013_make_buy_changed(self):
        self.assertEqual(self.item_case(mb="make"), [("C013", ("B",))])

    def test_c014_item_uom_changed(self):
        self.assertEqual(self.item_case(uom="FT"), [("C014", ("B",))])

    def test_item_on_no_line_is_not_compared(self):
        new_items = [item("A", "make"), item("B"), item("C", rev="Z")]
        got = self.codes(self.base(), [line("A", "B")], new_items, [line("A", "B")])
        self.assertEqual(got, [])
