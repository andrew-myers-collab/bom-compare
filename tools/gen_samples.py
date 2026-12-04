"""Write the synthetic sample snapshots. Deterministic: same input, same files."""
import csv
import sys
from pathlib import Path

ITEM_HEADER = ["item", "rev", "description", "uom", "make_buy", "unit_cost"]
BOM_HEADER = ["parent", "child", "qty", "uom", "find_no"]

A_ITEMS = [
    ["DEMO-1000", "A", "Demo top assembly", "EA", "make", "10.0000"],
    ["DEMO-2001", "A", "Demo frame", "EA", "make", "5.5000"],
    ["DEMO-2002", "A", "Demo bracket", "EA", "make", "4.2500"],
    ["DEMO-2003", "A", "Demo cover", "EA", "make", "3.0000"],
    ["DEMO-3001", "B", "Hex screw M4x10", "EA", "buy", "0.0800"],
    ["DEMO-3002", "A", "Demo washer", "EA", "buy", "0.4500"],
    ["DEMO-3003", "B", "Demo clip", "EA", "buy", "2.1000"],
    ["DEMO-3004", "A", "Demo pin", "EA", "buy", "0.7500"],
    ["DEMO-3005", "A", "Demo plate", "EA", "buy", "0.3200"],
    ["DEMO-3006", "A", "Demo spring", "EA", "buy", "1.2500"],
    ["DEMO-3008", "A", "Demo nut", "EA", "buy", "0.1500"],
]

A_LINES = [
    ["DEMO-1000", "DEMO-2001", "1", "EA", "10"],
    ["DEMO-1000", "DEMO-2002", "2", "EA", "20"],
    ["DEMO-1000", "DEMO-2003", "1", "EA", "30"],
    ["DEMO-2001", "DEMO-3001", "4", "EA", "10"],
    ["DEMO-2001", "DEMO-3004", "2", "EA", "20"],
    ["DEMO-2001", "DEMO-3005", "1", "EA", "30"],
    ["DEMO-2002", "DEMO-3001", "2", "EA", "10"],
    ["DEMO-2002", "DEMO-3003", "3", "EA", "20"],
    ["DEMO-2002", "DEMO-3006", "5", "EA", "30"],
    ["DEMO-2003", "DEMO-3004", "6", "EA", "10"],
    ["DEMO-2003", "DEMO-3002", "1", "EA", "20"],
    ["DEMO-2003", "DEMO-3008", "2", "EA", "40"],
]

CYCLE_ITEMS = [
    ["DEMO-1000", "A", "Demo top assembly", "EA", "make", "10.0000"],
    ["DEMO-2001", "A", "Demo frame", "EA", "make", "5.5000"],
    ["DEMO-2005", "A", "Demo loop part", "EA", "make", "1.0000"],
    ["DEMO-3008", "A", "Demo self part", "EA", "make", "0.1500"],
]

CYCLE_LINES = [
    ["DEMO-1000", "DEMO-2001", "1", "EA", "10"],
    ["DEMO-1000", "DEMO-3008", "1", "EA", "20"],
    ["DEMO-2001", "DEMO-2005", "1", "EA", "10"],
    ["DEMO-2005", "DEMO-2001", "1", "EA", "10"],
    ["DEMO-3008", "DEMO-3008", "1", "EA", "10"],
]


def rev_b():
    """Apply the planted changes to rev_a."""
    items = {r[0]: list(r) for r in A_ITEMS}
    items["DEMO-3003"][1] = "C"
    items["DEMO-2002"][2] = "Demo bracket Mk2"
    items["DEMO-3006"][5] = "1.4000"
    items["DEMO-3007"] = ["DEMO-3007", "B", "Demo spacer", "EA", "buy", "0.9000"]
    items["DEMO-3009"] = ["DEMO-3009", "A", "Demo cable", "EA", "buy", "0.2000"]
    items["DEMO-3099"] = ["DEMO-3099", "A", "Demo spare", "EA", "buy", "9.9900"]
    lines = {(r[0], r[1]): list(r) for r in A_LINES}
    del lines[("DEMO-2001", "DEMO-3004")]
    lines[("DEMO-2001", "DEMO-3001")][2] = "6"
    lines[("DEMO-2003", "DEMO-3002")][4] = "30"
    lines[("DEMO-2002", "DEMO-3007")] = ["DEMO-2002", "DEMO-3007", "4", "EA", "40"]
    lines[("DEMO-2003", "DEMO-3009")] = ["DEMO-2003", "DEMO-3009", "3", "FT", "50"]
    return list(items.values()), list(lines.values())


def _write(folder, items, lines):
    folder.mkdir(parents=True, exist_ok=True)
    for name, header, rows in (("items.csv", ITEM_HEADER, items), ("bom.csv", BOM_HEADER, lines)):
        with open(folder / name, "w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle, lineterminator="\n")
            writer.writerow(header)
            writer.writerows(sorted(rows, key=lambda r: tuple(r[:2]) if name == "bom.csv" else r[0]))


def generate(outdir):
    out = Path(outdir)
    _write(out / "rev_a", A_ITEMS, A_LINES)
    _write(out / "rev_b", *rev_b())
    _write(out / "cycle", CYCLE_ITEMS, CYCLE_LINES)


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "samples"
    generate(target)
    print("wrote samples")
