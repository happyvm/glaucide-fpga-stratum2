#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the two routed SFD implementations without exporting their netlists."""

import csv
import re
import sys
from decimal import Decimal
from pathlib import Path

HERE = Path(__file__).resolve().parent
REFERENCE = HERE.parents[1] / "r02-20270101" / "floor39"
SLICES = 15850
TARGET = SLICES * 4 // 5


def metrics(base):
    with (base / "metrics.csv").open(newline="") as stream:
        m = {
            r["metric"]: Decimal(r["count_or_slack_ns"])
            for r in csv.DictReader(stream)
            if r["count_or_slack_ns"]
        }
    with (base / "release.csv").open(newline="") as stream:
        (release,) = csv.DictReader(stream)
    assert (
        release["rows"],
        release["prohibited_before"],
        release["prohibited_after"],
    ) == ("39", "3198", "0")
    assert m["Slice"] == int(release["occupied"]) <= SLICES - 3198
    for key in ("setup", "hold"):
        assert m[key] == Decimal(release[key + "_ns"]) > 0
    m["occupied_pct"] = 100 * m["Slice"] / SLICES
    m["spare_to_80_pct"] = TARGET - m["Slice"]
    m["free_in_floor39"] = SLICES - 3198 - m["Slice"]
    return m


def summary():
    before, after = metrics(REFERENCE), metrics(HERE)
    assert before.keys() == after.keys()
    yield ["metric", "83143b8", "nd6", "delta"]
    for key in before:
        values = [before[key], after[key], after[key] - before[key]]
        if key == "occupied_pct":
            values = [v.quantize(Decimal("0.01")) for v in values]
        yield [key, *values]


def endpoints(folder, reference):
    # Parse only the two limiting paths. Compare slacks with the global STA.
    timing = (folder / "timing_hold50.rpt").read_text()
    yield [
        "check",
        "slack_ns",
        "clock_group",
        "source",
        "destination",
        "data_ns",
        "levels",
        "logic_ns",
        "routing_ns",
        "clock_skew_ns",
    ]
    for check in ("Setup", "Hold"):
        rows = []
        for path in re.split(r"^Slack \(MET\) :", timing, flags=re.MULTILINE)[1:]:
            # Unconstrained paths after the last MET record have no Slack heading.
            path = path.split("  Source Clock Delay", 1)[0]
            fields = dict(
                re.findall(
                    r"^  (Source|Destination|Path Type|Path Group|Logic Levels|Data Path Delay|Clock Path Skew):\s+(\S+)",
                    path,
                    re.MULTILINE,
                )
            )
            if fields.get("Path Type") != check:
                continue
            slack = Decimal(path.split()[0].removesuffix("ns"))
            delay = Decimal(fields["Data Path Delay"].removesuffix("ns"))
            parts = re.search(r"\(logic ([\d.]+)ns .*?route ([\d.]+)ns ", path)
            assert parts
            logic, routing = map(Decimal, parts.groups())
            assert abs(delay - logic - routing) <= Decimal("0.001")
            rows.append(
                (
                    slack,
                    fields["Path Group"],
                    fields["Source"],
                    fields["Destination"],
                    delay,
                    int(fields["Logic Levels"]),
                    logic,
                    routing,
                    Decimal(fields["Clock Path Skew"].removesuffix("ns")),
                )
            )
        worst = min(rows)
        assert reference[check.lower()] == worst[0]
        yield [check, *worst]


def hierarchy(folder, reference):
    text = (folder / "utilization_hier.rpt").read_text()
    yield ["block", "lut", "logic", "lutram", "srl", "ff", "ramb36", "ramb18", "dsp"]
    for name in ("board", "client", "icmp6", "tx_path_store"):
        module = "(top)" if name == "board" else "arty_top_core_" + name
        (row,) = [
            fields
            for line in text.splitlines()
            if line.count("|") == 11
            and (fields := line.split("|"))[2].strip() == module
            and not fields[1].strip().startswith("(")
        ]
        counts = list(map(int, row[3:-1]))
        assert len(counts) == 8 and counts[0] == sum(counts[1:4])
        if name == "board":
            assert counts[0] == reference["Slice LUTs"]
            assert counts[4] == reference["Slice Registers"]
            assert counts[5] * 2 + counts[6] == 2 * reference["Block RAM Tile"]
            assert counts[7] == reference["DSPs"]
        yield [name, *counts]


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Enable Python assertions")
    output = csv.writer(sys.stdout, lineterminator="\n")
    if len(sys.argv) == 1:
        output.writerows(summary())
    else:
        task, profile, reports = sys.argv[1:]
        values = metrics({"83143b8": REFERENCE, "nd6": HERE}[profile])
        output.writerows(
            {"paths": endpoints, "blocks": hierarchy}[task](Path(reports), values)
        )
