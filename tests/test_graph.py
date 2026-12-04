from decimal import Decimal

from bom_compare import graph
from bom_compare.model import UnknownItem
from tests.helpers import TmpCase, item, line


def shared(self):
    """T uses A (x2) and B (x3). Both use the shared part S (x4 and x5)."""
    items = [item("T", "make"), item("A", "make"), item("B", "make"), item("S")]
    lines = [line("T", "B", "3", find="20"), line("T", "A", "2", find="10"),
             line("A", "S", "4"), line("B", "S", "5")]
    return self.snap(items, lines)


class GraphTests(TmpCase):
    def test_topological_order_ties_by_item_id(self):
        snap = shared(self)
        kids = graph.children_map(snap)
        order = graph.topo_order(graph.reachable(kids, "T"), kids)
        self.assertEqual(order, ["T", "A", "B", "S"])

    def test_extended_qty_through_shared_part(self):
        ext = graph.extended_qty(shared(self), "T")
        self.assertEqual(ext["S"], Decimal(23))  # 2*4 + 3*5
        self.assertEqual(ext["A"], Decimal(2))
        self.assertEqual(ext["T"], Decimal(1))

    def test_explode_levels(self):
        rows = graph.explode(shared(self), "T")
        self.assertEqual([(r[0], r[1]) for r in rows],
                         [(0, "T"), (1, "A"), (2, "S"), (1, "B"), (2, "S")])
        self.assertEqual([r[3] for r in rows if r[1] == "S"], [Decimal(8), Decimal(15)])

    def test_where_used_two_paths(self):
        used = graph.where_used(shared(self), "S")
        self.assertEqual([p.items for p in used.paths], [("S", "A", "T"), ("S", "B", "T")])
        self.assertEqual(used.ext, {"T": Decimal(23)})

    def test_where_used_of_root_is_empty(self):
        used = graph.where_used(shared(self), "T")
        self.assertEqual(used.paths, [])
        self.assertEqual(used.ext, {})

    def test_unknown_item_exits_2(self):
        snap = shared(self)
        with self.assertRaises(UnknownItem):
            graph.where_used(snap, "NOPE")
        folder = self.snap_dir([item("T", "make"), item("S")], [line("T", "S")])
        code, _, err = self.run_cli("where-used", "NOPE", folder)
        self.assertEqual(code, 2)
        self.assertIn("NOPE", err)
        code, _, _ = self.run_cli("explode", folder, "--top", "NOPE")
        self.assertEqual(code, 2)

    def test_cycle_blocks_explode(self):
        folder = self.snap_dir([item("A", "make"), item("B", "make")], [line("A", "B"), line("B", "A")])
        code, _, err = self.run_cli("explode", folder, "--top", "A")
        self.assertEqual(code, 2)
        self.assertIn("A > B > A", err)

    def test_depth_of_ten_levels(self):
        names = [f"N{i:02d}" for i in range(11)]
        items = [item(n, "make") for n in names[:-1]] + [item(names[-1])]
        lines = [line(a, b, "2") for a, b in zip(names, names[1:])]
        snap = self.snap(items, lines)
        self.assertEqual(graph.extended_qty(snap, "N00")["N10"], Decimal(1024))
        used = graph.where_used(snap, "N10")
        self.assertEqual(len(used.paths), 1)
        self.assertEqual(len(used.paths[0].items), 11)
        self.assertEqual(used.ext, {"N00": Decimal(1024)})
