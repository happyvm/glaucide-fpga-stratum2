#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Attribute routed slice sites to groups without counting shared sites twice."""
import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path


def group(name):
    if name.endswith("_chan"):
        return "channels"
    if name in {"server", "client", "sync/selection", "sync/filter", "sync/servo"}:
        return name
    if name == "sync" or name.startswith("sync/"):
        return "sync/rest"
    if name.startswith(("debug_", "load_monitor")):
        return "debug"
    if name.startswith(("icmp", "udp", "ipv", "unreachable", "arp")) or name == "nbr":
        return "network"
    if name.startswith(("tx_", "rx_", "eth_", "fcs")):
        return "ethernet"
    return "other"


def summarize(sites, report, detail):
    owners, luts, ffs = (defaultdict(set) for _ in range(3))
    with sites.open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            loc, bel = row["site"], row["bel"].split(".")[1]
            owners[loc].add(row["owner"] if detail else group(row["owner"]))
            if bel.endswith("LUT"):
                # A5LUT and A6LUT share one physical LUT.
                luts[loc].add(bel[0])
            if bel.endswith("FF"):
                ffs[loc].add(bel)
    util = report.read_text()
    for label, count in (("Slice", len(owners)), ("Slice LUTs", sum(map(len, luts.values()))),
                         ("Slice Registers", sum(map(len, ffs.values())))):
        expected = set(re.findall(r"^\| " + label + r" +\| +(\d+) ", util, re.M))
        if expected != {str(count)}:
            raise ValueError((label, count, expected))
    groups = defaultdict(Counter)
    for loc, names in owners.items():
        for name in sorted(names):
            totals = groups[name]
            totals["touch"] += 1
            totals["share"] += 1 / len(names)
            if len(names) == 1:
                totals["exclusive"] += 1
                totals["lut"] += len(luts[loc])
                totals["ff"] += len(ffs[loc])
                if not luts[loc]:
                    totals["no_lut"] += 1
                if not ffs[loc]:
                    totals["no_ff"] += 1
    return groups


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sites", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("--detail", action="store_true", help="split groups into individual units")
    args = parser.parse_args()
    groups = summarize(args.sites, args.report, args.detail)
    out = csv.writer(sys.stdout, lineterminator="\n")
    fields = ("touch", "exclusive", "lut", "ff", "no_lut", "no_ff")
    out.writerow(["group", "shared_weighted_total", *fields])
    for name in sorted(groups, key=lambda g: (-groups[g]["share"], g)):
        row = groups[name]
        out.writerow([name, f'{row["share"]:.2f}', *[row[k] for k in fields]])


if __name__ == "__main__":
    main()
