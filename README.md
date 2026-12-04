# bom-compare

[![ci](https://github.com/andrew-myers-collab/bom-compare/actions/workflows/ci.yml/badge.svg)](https://github.com/andrew-myers-collab/bom-compare/actions/workflows/ci.yml)

When a bill of material (BOM) changes between two revisions, people compare spreadsheets by eye. They miss quantity changes deep in the structure, shared parts that change in two places, and cost effects at the top level. `bom-compare` reads two snapshots of a multi-level BOM and its item master. It lists added, removed, and changed lines and items, shows where-used paths, compares extended quantities and cost roll-ups, and finds cycles that make a structure impossible to explode. It lists differences only. It is not a change record and it does not approve a change.

## Quick start

Python 3.12 or later. Standard library only.

```
python tools/gen_samples.py
python -m bom_compare compare samples/rev_a samples/rev_b --multi --rollup
python -m unittest discover -s tests -t .
```

Other commands:

```
python -m bom_compare check samples/cycle
python -m bom_compare where-used DEMO-3001 samples/rev_b
python -m bom_compare explode samples/rev_b --top DEMO-1000
```

| Command | Exit 0 | Exit 1 | Exit 2 |
|---|---|---|---|
| `check SNAP [--format text\|json]` | no error finding | at least one error finding (warnings and info do not count) | file or column error |
| `compare OLD NEW [--top ITEM] [--multi] [--rollup] [--format text\|csv\|json\|md] [--out FILE]` | no change | at least one change | input error, or `--multi` or `--rollup` with a cycle in either snapshot |
| `where-used ITEM SNAP [--format text\|json]` | success | not used | unknown item |
| `explode SNAP --top ITEM [--format text\|csv]` | success | not used | cycle or unknown item |

`--top` defaults to every root of NEW. A root is an item that is a parent and never a child. With `--format csv`, the roll-up adds two more tables after a blank line.

## Input files

Each snapshot is a folder with two CSV files. Encoding is UTF-8 (a byte order mark is removed). The delimiter is a comma. The header row is required. Extra columns are ignored. A missing required column gives exit 2 and names the file and the column.

`items.csv` columns: `item` (unique, case-sensitive after trim), `rev`, `description`, `uom`, `make_buy` (`make` or `buy`), `unit_cost` (decimal, 0 or more; for a make item it is the cost added at that level).

```
DEMO-3001,B,Hex screw M4x10,EA,buy,0.0800
```

`bom.csv` columns: `parent`, `child`, `qty` (decimal above 0), `uom`, `find_no` (optional).

```
DEMO-2001,DEMO-3001,4,EA,10
```

## Codes

| Code | Level | Meaning |
|---|---|---|
| B020 | error | Cycle. Written `A > B > C > A`, rotated to start at the lowest item ID. |
| B021 | error | Line parent or child is not in `items.csv`. The line is dropped. |
| B022 | error | `qty` is not a decimal above 0. The line is dropped. |
| B023 | warning | More than one line with the same parent and child. Quantities are summed. `find_no` values are joined with `;`. |
| B024 | warning | Line `uom` differs from the child item `uom`. |
| B025 | warning | `make` item with no child lines. |
| B026 | warning | `buy` item with child lines. |
| B027 | info | Item in `items.csv` that is on no BOM line. |
| C001 | change | Line added. |
| C002 | change | Line removed. |
| C003 | change | Line `qty` changed. |
| C004 | change | Line `uom` changed. |
| C005 | change | Line `find_no` changed. |
| C010 to C014 | change | Item `rev`, `description`, `unit_cost`, `make_buy`, `uom` changed (items on a line in either snapshot). |
| M001 | change | Item is in the new structure only. |
| M002 | change | Item is in the old structure only. |
| M003 | change | Extended quantity changed (old, new, delta). |

## How extended quantity and roll-up work

For a top item T, take the part of the BOM reachable from T. Order it topologically (Kahn, ties broken by item ID). Set `ext[T] = 1`. For each item in order, add `ext[parent] * qty` to `ext[child]`. A shared part sums over all paths.

`cost(T) = sum over items i in the structure of ext[i] * unit_cost[i]`. The top item's own `unit_cost` counts once.

Worked example with 3 levels. T uses A (qty 2) and B (qty 3). A and B both use S (qty 4 and qty 5).

```
ext[T] = 1
ext[A] = 1 * 2 = 2
ext[B] = 1 * 3 = 3
ext[S] = ext[A] * 4 + ext[B] * 5 = 8 + 15 = 23
```

If `unit_cost` is 5 for T, 2 for A, 1 for B, and 0.5 for S, then `cost(T) = 5 + 2*2 + 3*1 + 23*0.5 = 23.5`.

## Cost attribution

For each item, take `ext` and `cost` from the old and the new snapshot (0 when the item is not in that structure):

```
qty_effect   = (ext_new - ext_old) * cost_old
price_effect = ext_new * (cost_new - cost_old)
```

The sum of both effects over all items equals `cost_new - cost_old` exactly. Per item, `qty_effect + price_effect = ext_new*cost_new - ext_old*cost_old`. The sum over all items of that term is `cost(new) - cost(old)`, because the cost formula is the sum of `ext * cost`. All values are `Decimal`, so no rounding error enters the sum. Rows are sorted by absolute total effect, largest first. Rows with no effect are not shown.

## Sample output

Real output of `python -m bom_compare compare samples/rev_a samples/rev_b --multi --rollup` (exit code 1):

```
== structure findings: samples/rev_a ==
(none)
== structure findings: samples/rev_b ==
B024 warning DEMO-2003 > DEMO-3009  line uom FT differs from item uom EA
B027 info    DEMO-3099  item is on no BOM line
== single-level changes ==
C001 line  DEMO-2002 > DEMO-3007  added qty 4
C001 line  DEMO-2003 > DEMO-3009  added qty 3
C002 line  DEMO-2001 > DEMO-3004  removed qty 2
C003 line  DEMO-2001 > DEMO-3001  qty 4 -> 6
C005 line  DEMO-2003 > DEMO-3002  find_no 20 -> 30
C010 item  DEMO-3003  rev B -> C
C011 item  DEMO-2002  description Demo bracket -> Demo bracket Mk2
C012 item  DEMO-3006  unit_cost 1.2500 -> 1.4000
== multi-level changes: top DEMO-1000 ==
M001 multi  DEMO-1000 / DEMO-3007  added ext_qty 8
M001 multi  DEMO-1000 / DEMO-3009  added ext_qty 3
M003 multi  DEMO-1000 / DEMO-3001  ext_qty 8 -> 10  delta +2
M003 multi  DEMO-1000 / DEMO-3004  ext_qty 8 -> 6  delta -2
== roll-up: top DEMO-1000 ==
DEMO-1000  old 59.8100  new 67.7700  delta +7.9600
item       qty_effect  price_effect    total
DEMO-3007     +0.0000       +7.2000  +7.2000
DEMO-3004     -1.5000       +0.0000  -1.5000
DEMO-3006     +0.0000       +1.5000  +1.5000
DEMO-3009     +0.0000       +0.6000  +0.6000
DEMO-3001     +0.1600       +0.0000  +0.1600
sum           -1.3400       +9.3000  +7.9600
changes: 12
```

The B024 finding and the second C001 line (`DEMO-2003 > DEMO-3009`) come from one planted line. A line uom that differs from the item uom in `rev_b` only needs a line that exists in `rev_b` only, and a new line is always a C001.

## Design notes

- Decimal only. Quantities and costs are read from text as `decimal.Decimal`. A wide context keeps sums exact. Rounding (4 places for cost, 6 for quantity, `ROUND_HALF_UP`) happens only when text is printed.
- Cycle report. An iterative depth-first search with white, gray, and black marks finds each cycle. A gray child closes a cycle. Each cycle is rotated to start at its lowest item ID, so the report is stable. A self-line is a cycle.
- Duplicate lines are summed into one line (B023) before any compare, explosion, or roll-up.
- Item IDs are compared as text after trim, with case.
- The `explode` output shows the extended quantity along each path. The `ext_qty` of a shared part in the compare is the sum over all paths.

## Limits

Not supported: unit-of-measure conversion; scrap and yield factors; effectivity dates and serial effectivity; alternates and substitutes; phantom handling; routing and labor; currency conversion; ERP connections or file formats other than CSV; reference designator diff; graphical output; change approval. The tool does not convert units and does not guess a missing cost.

Context only: the tool lists BOM differences. It does not control or approve design changes (see ISO 13485:2016 clause 7.3.9).

All data is synthetic.

License: MIT.
