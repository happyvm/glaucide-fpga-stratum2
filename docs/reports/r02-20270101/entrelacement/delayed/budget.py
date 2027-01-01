#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Conditional active TX budget for a poll already finished in NET at the step."""

import csv
import runpy
from pathlib import Path

BASE = Path(__file__).resolve().parents[3]


def counts():
    service = runpy.run_path(str(BASE / "s01-ntp-20270101/budget.py"))
    with (BASE / "s01-ntp-20270101/bounds.csv").open() as stream:
        (poll,) = [
            row for row in csv.DictReader(stream) if row["flow"] == "poll4_word40"
        ]
    tx = 40
    positions = 2 + 16 + 2
    crossing = 200
    prefix = service["WIRE"]
    pre = int(poll["feedback_ns"])
    assert (
        pre == 7 * 20 + service["UDP"] + service["BRIDGE"] + prefix + service["RETURN"]
    )
    assert service["BRIDGE"] == positions * (8990 + crossing)
    assert service["TIMEOUT"] == (1 << 19) * tx
    # Charge a full prefix for every residual word, even if the free
    # position returned much earlier. Allow a phase edge per interval.
    intervals = [
        (1, pre),
        (positions, prefix + crossing),
        (1, prefix),
        (1, service["RETURN"]),
    ]
    duration = sum(n * ns for n, ns in intervals)
    edges = sum(n * ((ns + tx - 1) // tx + 1) for n, ns in intervals)
    # Include TX transitions still propagating through the NET sampler.
    ticks = edges + 3
    assert ticks < 1 << 19
    return duration, ticks, (1 << 19) - ticks


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    print("active_ns,max_ticks,margin_ticks")
    print(*counts(), sep=",")
