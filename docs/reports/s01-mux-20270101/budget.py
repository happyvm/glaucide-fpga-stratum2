#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound time from each producer until its descriptor is visible to IP6."""

import csv
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = HERE.parent / "s01-passage-20270101"
bounds = {
    name: ns for name, h, ns in runpy.run_path(str(prior / "budget.py"))["budgets"]()
}
NET = 20
SILENCE = 5_000_000 * NET
O = bounds["icmp_offer_grant"] + NET
P = bounds["ip_no_slot"] + NET


def budgets():
    # Earlier new mux admissions, extra empty intervals, preparation delay.
    # Limit at the first 100 ms for the rows using error spacing.
    for name, before, extra, prep in [
        ("pending", 1, 0, 0),
        ("verified", 1, 0, 1),
        ("ie_head", 1, 0, 0),
        ("ie_publish", 1 + 1, 0, 1),
        ("echo_available", 2 + 1, 1, 0),
        ("ns_reply", 2 + 1, 1, 3),
    ]:
        # Count two initial ic6r descriptors separately. The empty
        # periods end on a publication or may still be open at the cut.
        older = 2 + before
        empty = before + 1 + extra
        to_head = prep * NET + older * O + empty * P
        assert to_head < SILENCE
        yield [
            name,
            older,
            empty,
            prep,
            to_head,
            *(
                to_head + bounds["icmp_offer_" + key]
                for key in ("grant", "commit", "fcs")
            ),
        ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(
        [
            "start",
            "older",
            "empty",
            "prep",
            "ic6r_ns",
            "grant_ns",
            "commit_ns",
            "fcs_ns",
        ]
    )
    output.writerows(budgets())
