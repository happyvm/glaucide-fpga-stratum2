#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile per-bank register placement, including channels nested in other blocks."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import re
import sys

BANKS = {"smp_chan": 364, "sync/a_chan": 364, "u6m_chan": 352,
         "sync/engine/st_chan": 425, "sync/engine/ss_chan": 356}
WIDTHS = {"net_auto": 0, "writes": 0, "shared": 0, "chan4": 4, "chan8": 8}


def measure(run, registers):
    width = WIDTHS[run.name]
    targets = defaultdict(dict)
    seen, locations, parents = set(), set(), set()
    with registers.open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            name, site, bel = row["name"], row["site"], row["bel"]
            bank, reg = name.removeprefix("u_top/core/").rsplit("/", 1)
            if name in seen or (site, bel) in locations or not bank.endswith("_chan"):
                raise ValueError(f"invalid channel cell {name}")
            seen.add(name)
            locations.add((site, bel))
            parts = bank.split("/")
            if parts[0].endswith("_chan") or (parts[:2] == ["sync", "engine"]
                                              and parts[2].endswith("_chan")):
                parents.add((site, bel))
            match = re.fullmatch(r"head_reg\[(\d+)\]", reg)
            if match and bank in BANKS:
                targets[bank][int(match[1])] = site
    occupants, all_ff, top = Counter(), set(), set()
    with (run / "sites.tsv").open() as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            pos = row["site"], row["bel"]
            occupants[row["site"]] += 1
            if row["bel"].endswith("FF"):
                all_ff.add(pos)
                if row["owner"].endswith("_chan"):
                    top.add(pos)
    if parents != top or not locations <= all_ff:
        raise ValueError("register inventories disagree")
    counts = Counter(site for site, bel in locations)
    if max(counts.values()) > 8:
        raise ValueError("invalid physical FF capacity")

    def summary(label, sites):
        exclusive = sum(occupants[s] == n for s, n in sites.items())
        return [run.name, label, sum(sites.values()), len(sites),
                sum(v <= 2 for v in sites.values()), sum(v == 8 for v in sites.values()),
                exclusive, len(sites) - exclusive, len(occupants) - len(sites)]

    groups = []
    for bank, size in BANKS.items():
        cells = targets[bank]
        if len(cells) != size:
            raise ValueError(f"expected {size} cells in {bank}")
        keys = sorted(cells)
        if width:
            for start in range(0, size - width + 1, width):
                indices = keys[start:start + width]
                sites = {cells[i] for i in indices}
                if len(sites) != 1:
                    raise ValueError(f"split group in {bank}")
                groups.append([f"chan_group_{len(groups)}", f"u_top/core/{bank}",
                               f"head_reg[{indices[0]}]", f"head_reg[{indices[-1]}]",
                               str(width), sites.pop()])
        yield summary(bank, Counter(cells.values()))
    if width:
        with (run / "route/reports/groups.tsv").open() as stream:
            rows = list(csv.reader(stream, delimiter="\t"))[1:]
        if rows != groups:
            raise ValueError("routed groups differ from checkpoint")
    yield summary("selected", Counter(s for bank in targets.values() for s in bank.values()))
    yield summary("all_channel_ff", counts)


if __name__ == "__main__":
    work, *runs = map(Path, sys.argv[1:])
    if not runs:
        raise SystemExit("measure.py EXTRACT_DIR RUN_DIR [RUN_DIR ...]")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["profile", "bank", "ff", "sites", "sites_1_to_2", "sites_8",
                     "exclusive", "shared", "outside"])
    for run in runs:
        writer.writerows(measure(run, work / run.name / "registers.tsv"))
