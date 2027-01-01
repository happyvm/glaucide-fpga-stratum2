#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compose the earlier idle-slot injection with the producer and receive bounds."""

import runpy
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parent / "s01-idle-20270101/budget.py"))
positions = prior["positions"]
early = min(positions) - 7
# Six NET channels, the fifth preceding SYS edge, two SYS channels,
# and the third preceding SYS edge at the read port of the RX RAM.
tail = 6 * 20 + 5 * 10 + 2 * 10 + 3 * 10
assert early * 20 > 121600 + tail
print(
    "earliest echo NET, elapsed ns, propagation ns, margin ns",
    early,
    early * 20,
    tail,
    early * 20 - 121600 - tail,
)


def words(n):
    return (n + 3) // 4


def echo(ip):
    # A possible suffix beyond IP length is part of the incoming Ethernet
    # frame. Count its words AND the outgoing padded frame.
    maximum = 1518 - 18 - ip
    return max(
        words(max(64, 18 + ip + body)) + words(maximum) - words(body)
        for body in range(8, maximum + 1)
    )


# One FCS transition, one prefix, two recent launches, one current grant.
common = 1 + 1 + 2 + 1


# Header work: five descriptor transfers, three checksum stages, two
# payload transfers and at most one client-side miss per client word.
def udp(n):
    return common + 3 + 5 + 3 + 2 * n + 12


control = common + 2 + 2
arp = words(64) + common
poll = words(94) + udp(12)
v4 = max(words(1518), echo(20)) + control
v6 = max(words(1518), echo(40)) + control
initial = max(echo(20), echo(40), words(1518)) + max(udp(17), control, common)
extra = arp + poll + v4 + v6
fixed = prior["prior"]["INITIAL"] + prior["tx"] // 2 + prior["previous"] * initial
slack = prior["tx"] - prior["prior"]["ARRIVAL"] - extra
assert (arp, poll, v4, v6, initial) == (21, 76, 393, 389, 446)
assert (fixed, slack) == (111100, 765)
n = fixed // slack + 1
assert (n - 1) * slack <= fixed < n * slack
print("ARP, poll, control4, control6, prior frame", arp, poll, v4, v6, initial)
print("extra per window", extra, "fixed", fixed, "slack", slack)
print(
    "first excluded complete windows",
    n,
    "upper bound from first opening ns",
    n * prior["net"] * 20,
)
