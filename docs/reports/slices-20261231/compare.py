#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare routed SFD reports. This table alone does not qualify a bitstream."""
import csv
from decimal import Decimal
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "t3-path-20261231"))
from measure import one, report, require

FIELDS = ["Slice LUTs", "Slice Registers", "Slice", "Block RAM Tile", "DSPs",
          "setup", "hold", "pulse_width", "nets", "cdc_safe"]


def main():
    if len(sys.argv) < 3:
        raise SystemExit("compare.py BASE_DIR CANDIDATE_DIR [...]")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["name", *FIELDS, "control_sets", "free_slices", "saved_slices", "slice_pct"])
    reference = None
    for name in sys.argv[1:]:
        base = Path(name)
        route = base / "route"
        data = {row[0]: row[1] for row in report(route, base / "paths")}
        util = (route / "reports/utilization.rpt").read_text()
        match = one(r"^\| Slice +\| +(\d+) +\| +0 +\| +0 +\| +(\d+) +\|", util)
        used, capacity = map(int, match)
        require(used == int(data["Slice"]) and capacity == 15850, "unexpected capacity")
        controls = one(r"^\| Unique Control Sets +\| +(\d+) +\|", util)
        if reference is None:
            reference = used
            label = "reference"
        else:
            label = base.name
        out.writerow([label, *[data[key] for key in FIELDS], controls, capacity - used,
                      reference - used, f"{Decimal(100 * used) / capacity:.2f}"])


if __name__ == "__main__":
    main()
