#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Separate channel-only slices and count channel FF across all sites."""
import csv
from collections import Counter
from pathlib import Path
import sys


def measure(run):
    channel, rest = set(), set()
    registers = Counter()
    with (run / "sites.tsv").open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            loc = row["site"]
            if row["owner"].endswith("_chan"):
                channel.add(loc)
                if row["bel"].endswith("FF"):
                    registers[loc] += 1
            else:
                rest.add(loc)
    with (run / "sites.csv").open() as stream:
        summary, = [r for r in csv.DictReader(stream) if r["group"] == "channels"]
    if (len(channel) != int(summary["touch"]) or len(channel - rest) != int(summary["exclusive"])
            or not registers or max(registers.values()) > 8):
        raise ValueError(f"{run}: inconsistent channel occupancy")
    return (run.name, len(channel | rest), len(channel - rest), len(channel & rest),
            len(rest - channel), sum(registers.values()), len(registers),
            sum(n <= 2 for n in registers.values()), sum(n == 8 for n in registers.values()))


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["profile", "total", "only_channels", "mixed", "no_channel", "channel_ff",
                     "sites_channel_ff", "sites_1_to_2_channel_ff", "sites_8_channel_ff"])
    for run in map(Path, sys.argv[1:]):
        writer.writerow(measure(run))
