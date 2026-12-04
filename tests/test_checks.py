from tests.helpers import TmpCase, item, line


def keys(snap, code):
    return [f.key for f in snap.findings if f.code == code]


class CheckTests(TmpCase):
    def test_b020_two_node_cycle(self):
        snap = self.snap([item("A", "make"), item("B", "make")], [line("A", "B"), line("B", "A")])
        self.assertEqual(keys(snap, "B020"), ["A > B > A"])

    def test_b020_self_line(self):
        snap = self.snap([item("A", "make")], [line("A", "A")])
        self.assertEqual(keys(snap, "B020"), ["A > A"])

    def test_two_cycles_once_each_stable_rotation(self):
        items = [item(n, "make") for n in "ABCXYR"]
        lines = [line("C", "A"), line("A", "B"), line("B", "C"),
                 line("Y", "X"), line("X", "Y"), line("R", "C"), line("R", "X")]
        snap = self.snap(items, lines)
        self.assertEqual(keys(snap, "B020"), ["A > B > C > A", "X > Y > X"])

    def test_b021_missing_item(self):
        snap = self.snap([item("A", "make")], [line("A", "ZZ")])
        self.assertEqual(keys(snap, "B021"), ["A > ZZ"])
        self.assertEqual(snap.lines, {})

    def test_b024_uom_differs(self):
        snap = self.snap([item("A", "make"), item("B")], [line("A", "B", uom="FT")])
        self.assertEqual(keys(snap, "B024"), ["A > B"])

    def test_b025_make_without_children(self):
        snap = self.snap([item("A", "make")], [])
        self.assertEqual(keys(snap, "B025"), ["A"])

    def test_b026_buy_with_children(self):
        snap = self.snap([item("A"), item("B")], [line("A", "B")])
        self.assertEqual(keys(snap, "B026"), ["A"])

    def test_b027_orphan_item(self):
        snap = self.snap([item("A", "make"), item("B"), item("Z")], [line("A", "B")])
        self.assertEqual(keys(snap, "B027"), ["Z"])
        self.assertEqual([f.severity for f in snap.findings if f.code == "B027"], ["info"])
