#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Partition all routed slice sites and isolate the five UDP metadata channels."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from occupancy import summarize

FIFOS = {name + '_chan' for name in ('n4m', 'n6m', 'c4m', 'c6m', 'cm')}


def packing(base):
    reports = base / 'route/reports'
    sites = base / 'sites.tsv'
    summarize(sites, reports / 'utilization.rpt', True)
    functions = defaultdict(set)
    owners = defaultdict(set)
    with sites.open() as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            site, bel = row['site'], row['bel']
            owners[site].add(row['owner'])
            if bel.endswith('LUT'):
                functions[site].add('LUT')
            elif bel.endswith('FF'):
                functions[site].add('FF')
    counts = Counter(''.join(sorted(functions[s])) for s in owners)
    exclusive = sum(names <= FIFOS for names in owners.values())
    shared = sum(bool(names & FIFOS) and not names <= FIFOS for names in owners.values())
    units = {}
    for line in (reports / 'utilization_hier.rpt').read_text().splitlines():
        fields = [s.strip() for s in line.split('|')]
        if len(fields) >= 8 and fields[1] in FIFOS:
            if fields[1] in units:
                raise ValueError(fields[1])
            units[fields[1]] = (int(fields[3]), int(fields[7]))
    if set(units) != FIFOS:
        raise ValueError('incomplete FIFO inventory')
    lut, ff = map(sum, zip(*units.values()))
    return (len(owners), counts['LUT'], counts['FF'], counts['FFLUT'], counts[''],
            exclusive, shared, lut, ff)


if __name__ == '__main__':
    if len(sys.argv) < 3:
        sys.exit('usage: packing.py original-dir candidate-dir [placement ...]')
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('placement,ports,slices,lut_only,ff_only,both,neither,fifo_only,shared,fifo_lut,fifo_ff'.split(','))
    for mode in sys.argv[3:] or ['area', 'seq']:
        for bits, root in zip((32, 17), sys.argv[1:3]):
            out.writerow([mode, bits, *packing(Path(root) / mode)])
