#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Full top replay. All workloads use the local MII testbench."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from traffic import run


def jobs():
    # Keep one ARP arriving per service window, independently of observed grants.
    def periodic(n):
        return ["learn"] + ["arp"] * 65 + ["ntp4"] + ["arp", "gap"] * (n + 2) + ["ntp6"]

    def mixed():
        return (
            ["learn"]
            + ["arp"] * 65
            + ["ntp4", "arp", "error6", "long4"]
            + ["arp", "short4", "ns6"] * 3
            + ["ntp6"]
        )

    for name, delay in [
        ("early", 837780),
        ("last", 837800),
        ("same", 837820),
        ("late", 837840),
    ]:
        yield name, periodic(8), delay, -1, 8, 8
    for name, delay, count in [
        ("continuous", 0, 0),
        ("one_stop", 837820, 0),
        ("repeat", 837820, 128),
    ]:
        yield name, periodic(128), delay, -1, 8, count
    for name, delay, count in [
        ("cold_line", 0, 0),
        ("cold_stop", 837820, 0),
        ("cold_repeat", 837820, 128),
        ("cold_last", 837800, 128),
    ]:
        yield name, ["silent"] + periodic(128)[1:], delay, -1, 8, count
    # Natural upstream retry at 31.25 ms. One MII symbol is two NET periods.
    for offset in [-1, 0, 1, 24]:
        yield (
            f"natural{offset}",
            ["learn", 779320 + offset, "ntp4", "ntp6"],
            0,
            -1,
            8,
            0,
        )
    for offset in range(40):
        phase = offset + 1
        yield "mix" + str(phase), mixed(), 842240, 30000, phase, 0
        yield "line" + str(phase), mixed(), 0, 30000, phase, 0
    for offset in range(0, 81, 2):
        yield (
            "poll" + str(offset),
            ["learn", "ntp4", "ns6", "arp", "short4", "ntp6"],
            0,
            3800 + offset,
            8,
            0,
        )
    for name, delay in [
        ("edge_before", 851860),
        ("edge_last", 851880),
        ("edge_same", 851900),
    ]:
        yield name, mixed(), delay, 30000, 8, 0
    for name, tokens in [
        ("v4", ["long4"]),
        ("v6", ["long6"]),
        ("arp", ["arp"]),
        ("alt", ["long4", "long6"]),
        ("neighbor", ["ns6", "arp"]),
        ("small", ["short4", "short6"]),
        ("quote", ["error6", "long4"]),
    ]:
        for family in [4, 6]:
            plan = ["learn"] + (tokens + [f"ntp{family}"]) * 6
            yield name + str(family), plan, 0, 4500, 8, 0


def main(exe, folder):
    def task(row):
        name, *params = row
        run(exe, folder / name, *params)
        return name

    with ThreadPoolExecutor(8) as pool:
        for name in pool.map(task, jobs()):
            print(name, flush=True)


if __name__ == "__main__":
    main(*(Path(v).resolve() for v in sys.argv[1:]))
