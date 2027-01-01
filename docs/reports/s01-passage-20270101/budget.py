#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound a contiguous interval without the target event, in nominal clocks."""

import csv
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MASK = 16735 * 20
BRIDGE = 20 * (8990 + 200)
WIRE = runpy.run_path(str(HERE.parent / "store-20261231/budget.py"))["BOUND_NS"]
SKIP = 4096
RX = 121600 + 220
# Map k to 2*k-320 over the entire interval, without wrapping at 8192.
# Even with seven edges of lookback the initial echoes have finished RX.
assert (2 * SKIP - 320 - 7) * 20 > RX
assert 6400 <= 320 * 20 and 320 * 20 + 40 <= 164000
# Per new control, one parity only, with up to seven edges of lookback.
late = (RX // 20 + 1 + 7 + 1) // 2
assert late == 3050
assert WIRE == 493550


# H: new Ethernet grants. A: new IP grants (two FIFO pairs initially
# anywhere between empty and full). U: new UDP descriptors.
def ceiling(h):
    frames = 5 + h
    heads = h + 4
    a = h + 8
    u = a + 4
    busy = 88 + 30 + 1044 * 8 + 86 * 40 + frames * 3076
    # FCS words, non-emitting terminal, prefix, current and recent grants.
    idle = SKIP + frames * (380 + 1 + 1) + 3 * h
    # Zero Ethernet debt: h launch or IP admission. Missing data:
    # each of h, a, u may be invoked at a separate fixed offset.
    idle += heads + a + heads + a + u
    # One initial active control per family. Include possible excess
    # bytes absorbed by IP after its advertised length.
    idle += 370 * (a + 2) + late * a
    return (busy + idle + 1) * 40


# Up to 3 Ethernet grants per persistent head, plus its first publication
# and one uncharged opportunity per IP admission. Include simultaneous events.
def ip(positions, admissions):
    return (3 + 1) * positions + admissions


def budgets():
    for name, h in [("eth", 0), ("ip", ip(4, 0))]:
        yield name + "_no_slot", h, ceiling(h)
    for name, grant, ether, after in [
        ("arp", 3, 3, 0),
        ("icmp", ip(5, 1) + 1, ip(6, 2), ip(4, 0)),
    ]:
        yield name + "_open_grant", grant, ceiling(grant)
        yield name + "_offer_grant", grant, MASK + ceiling(grant)
        yield name + "_open_eth", ether, ceiling(ether)
        # Through the terminal, five other headers can enter behind it.
        yield name + "_open_net", ether + 5, ceiling(ether + 5)
        yield name + "_offer_net", ether + 5, MASK + ceiling(ether + 5)
        yield name + "_offer_commit", ether + 5, MASK + ceiling(ether + 5) + BRIDGE
        yield name + "_offer_fcs", ether + 5, MASK + ceiling(ether + 5) + BRIDGE + WIRE
        # Start immediately AFTER grant. Count the initial NET period.
        yield name + "_grant_fcs", after + 5, 20 + ceiling(after + 5) + BRIDGE + WIRE


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(["interval", "max_new_eth", "ns"])
    out.writerows(budgets())
