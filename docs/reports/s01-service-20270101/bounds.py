#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Conditional sizing up to commit, plus the full store bound."""

import runpy
from math import ceil
from pathlib import Path

REPORTS = Path(__file__).resolve().parents[1]
budget = runpy.run_path(str(REPORTS / "tx-guard-20261230/bound/bound.py"))["budget"]
service = runpy.run_path(str(REPORTS / "store-20261231/budget.py"))
step = budget(
    rounds=1, source_cycles=8192, network_cycles=16, frame_cycles=128, tx_ns=40
)["round_ns"]
after = service["BOUND_NS"]
guard = 10**15 // (64 * 1000501)
notice = 96 * 40
if (step, after, guard) != (2521600, 493550, 15617175):
    raise ValueError((step, after, guard))
print(
    "flow,prefix_net,passages,to_commit_ns,commit_sfd_ns,commit_fcs_ns,to_sfd_ns,to_fcs_ns,li1_margin_ns,li2_margin_ns"
)
for name, prefix, count, minimum in [
    ("arp_grant", 0, 1, 64),
    ("control_ip_grant", 0, 3, 64),
    ("udp_published", 0, 5, 94),
    ("poll4_udp_grant", 64 + 64, 10, 94),
    ("reply4_route", 192 + 18, 5, 94),
    ("reply4_signed_route", 192 + 143, 5, 114),
    ("reply6_route", 192 + 18, 5, 114),
    ("reply6_signed_route", 192 + 143, 5, 134),
    ("poll4_word40", 7, 5, 94),
    ("poll_signed_word40", 132, 5, 114),
    ("reply4_last", 64, 5, 94),
    ("reply4_signed_last", 64, 5, 114),
    ("reply6_last", 64, 5, 114),
    ("reply6_signed_last", 64, 5, 134),
]:
    commit = prefix * 20 + count * step
    fcs = commit + after
    margin = guard - notice - fcs if name.endswith("_last") else ""
    tail = minimum * 2 * 40
    print(
        name,
        prefix,
        count,
        commit,
        after - tail,
        after,
        fcs - tail,
        fcs,
        margin,
        margin,
        sep=",",
    )
if ceil(after / 40) != 12339:
    raise ValueError("active TX bound")
