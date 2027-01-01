#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count disjoint slice sites and attributed queue resources on routed DCPs."""
import csv
from pathlib import Path
import sys
from prepare import WIDTHS

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from occupancy import summarize


def measure(route, inspect):
    sites = route/'sites.tsv'
    summarize(sites, route/'route/reports/utilization.rpt', True)
    queues = {k+'_chan' for k in WIDTHS}
    fifo, outside, lut, ff = (set() for _ in range(4))
    with sites.open() as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            site = row['site']
            (fifo if row['owner'] in queues else outside).add(site)
            if row['bel'].endswith('LUT'):
                lut.add(site)
            if row['bel'].endswith('FF'):
                ff.add(site)
    units = {}
    for line in (inspect/'hier.rpt').read_text().splitlines():
        fields = [x.strip() for x in line.split('|')]
        if len(fields) > 9 and fields[1] in queues:
            if fields[1] in units:
                raise ValueError(fields[1])
            units[fields[1]] = tuple(int(fields[k]) for k in (3,5,7,8,9))
    if set(units) != queues or not fifo:
        raise ValueError((inspect,units))
    with (inspect/'timing.csv').open() as stream:
        paths = list(csv.DictReader(stream))
    if len(paths) != 4 or {r['queue'] for r in paths} != set(WIDTHS):
        raise ValueError(inspect)
    if min(float(r[k]) for r in paths for k in ('setup_ns','hold_ns')) < 0:
        raise ValueError('timing')
    return [len(fifo|outside),len(lut&ff),len(lut-ff),len(ff-lut),len((fifo|outside)-lut-ff),
            len(fifo-outside),len(fifo&outside),len(outside-fifo),*map(sum,zip(*units.values()))]


if __name__ == '__main__':
    base, work = map(Path, sys.argv[1:3])
    variants = sys.argv[3:] or ['distributed','block']
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(('variant,slices,lut_ff,lut_only,ff_only,other,fifo_only,shared,outside,'
                  'fifo_lut,fifo_lutram,fifo_ff,fifo_ramb36,fifo_ramb18').split(','))
    for variant in ['base', *variants]:
        profile = 'net_auto' if variant == 'banks' else 'region'
        route = base if variant == 'base' else work/variant/profile
        out.writerow([variant, *measure(route, work/(variant+'-inspect'))])
