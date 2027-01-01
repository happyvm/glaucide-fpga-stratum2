#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract timing, area and hierarchy from private, routed R02 checkpoints."""

import csv
import runpy
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
ND6 = HERE.parents[3] / "r02-nd6-20270101/floor39"
BASE = runpy.run_path(str(ND6 / "compare.py"))
STAGES = ("before", "age", "final")


def table():
    profiles = [ND6, HERE / "before", HERE / "age", HERE]
    values = [BASE["metrics"](path) for path in profiles]
    assert all(v.keys() == values[0].keys() for v in values)
    yield ["metric", "nd6", *STAGES, "delta_final_nd6"]
    for key in values[0]:
        row = [v[key] for v in values]
        row.append(row[-1] - row[0])
        if key == "occupied_pct":
            row = [v.quantize(Decimal("0.01")) for v in row]
        yield [key, *row]


def clocks(folder, reference):
    timing = (folder / "timing_hold50.rpt").read_text()
    table = timing.split("Intra Clock Table", 1)[1].split("Inter Clock Table", 1)[0]
    yield ["clock", "setup_ns", "hold_ns", "endpoints"]
    for clock in (
        "clkout0_sys",
        "clkout2_net",
        "clkout1_25",
        "eth_rx_clk",
        "eth_tx_clk",
    ):
        (row,) = [
            fields
            for line in table.splitlines()
            if (fields := line.split()) and fields[0] == clock
        ]
        assert row[4] == row[8] and int(row[4]) > 0
        assert all(Decimal(row[k]) == 0 for k in (2, 3, 6, 7))
        assert Decimal(row[1]) >= reference["setup"]
        assert Decimal(row[5]) >= reference["hold"]
        yield [clock, row[1], row[5], row[4]]


def blocks(folder, reference):
    yield from BASE["hierarchy"](folder, reference)
    lines = (folder / "utilization_hier.rpt").read_text().splitlines()
    for name in (
        "engine",
        "selection",
        "servo",
        "state",
        "sel_chan",
        "sv_chan",
        "ss_chan",
    ):
        (fields,) = [
            row
            for line in lines
            if line.count("|") == 11
            and (row := line.split("|"))[1].strip() == name
            and row[2]
            .strip()
            .startswith(("arty_top_core_sync_engine", "arty_top_txhdl_chan_selected"))
        ]
        counts = list(map(int, fields[3:-1]))
        assert len(counts) == 8 and counts[0] == sum(counts[1:4])
        yield [name, *counts]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable assertions")
    output = csv.writer(sys.stdout, lineterminator="\n")
    if len(sys.argv) == 1:
        output.writerows(table())
    else:
        task, profile, reports = sys.argv[1:]
        path = {
            "nd6": ND6,
            "final": HERE,
            "witness": HERE.parent / "confirmation/floor39",
            "arty": HERE.parents[2] / "arty/floor39",
            "before": HERE / "before",
            "age": HERE / "age",
        }[profile]
        method = {"paths": BASE["endpoints"], "blocks": blocks, "clocks": clocks}[task]
        output.writerows(method(Path(reports), BASE["metrics"](path)))
