#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count sites containing logic from the chosen module once, including mixed sites."""
from pathlib import Path
import csv
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from occupancy import summarize


def compare(original, candidate, unit="filter", variant="filter"):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    extra = ['reset_ff'] if unit == 'selection' else []
    writer.writerow(['variant','slices',f'{unit}_sites','exclusive','shared','outside',
                     f'{unit}_lut',f'{unit}_lutram',f'{unit}_ff',f'{unit}_carry4','lut_and_ff','lut_only','ff_only','other', *extra])
    for name, run in [('reference', original), (variant, candidate)]:
        reports = run/'route/reports'
        sites = run/'sites.tsv'
        group = summarize(sites, reports/'utilization.rpt', True)[f'sync/{unit}']
        seen, lut, ff = set(), set(), set()
        carry = 0
        with sites.open() as stream:
            for cell in csv.DictReader(stream, delimiter='\t'):
                site, bel = cell['site'], cell['bel']
                seen.add(site)
                if bel.endswith('LUT'):
                    lut.add(site)
                if bel.endswith('FF'):
                    ff.add(site)
                if cell['owner'] == f'sync/{unit}' and bel.endswith('.CARRY4'):
                    carry += 1
        count = len(seen)
        table = [[col.strip() for col in line.split('|')]
                 for line in (reports/'utilization_hier.rpt').read_text().splitlines()]
        row, = [r for r in table if len(r)>7 and r[2]==f'arty_top_core_sync_engine_{unit}']
        values = []
        if extra:
            reset, = [r for r in table if len(r)>7 and r[1]=='u_reset' and r[2]=='arty_reset']
            values.append(reset[7])
        touch, own = group['touch'], group['exclusive']
        if not 0 < own <= touch < count:
            raise ValueError(group)
        writer.writerow([name, count, touch, own, touch-own, count-touch, row[3], row[5], row[7], carry,
                         len(lut & ff), len(lut - ff), len(ff - lut), len(seen - lut - ff), *values])


if __name__ == '__main__':
    compare(*map(Path,sys.argv[1:3]), *sys.argv[3:])
