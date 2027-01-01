#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count disjoint slice sites and routed FF for the twelve TX metadata links."""
import csv
from collections import Counter
from pathlib import Path
import re
import sys
from prepare import PAIRS


def measure(run):
    selected, rest = set(), set()
    registers = Counter()
    groups = {name + '_chan' for name in PAIRS}
    with (run/'sites.tsv').open() as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            owner = row['owner']
            if owner in groups:
                selected.add(row['site'])
                if row['bel'].endswith('FF'):
                    registers[owner] += 1
            else:
                rest.add(row['site'])
    folder = run / 'route/reports'
    used, = re.findall(r'^\| Slice +\| +(\d+) +\|', (folder/'utilization.rpt').read_text(), re.M)
    if len(selected | rest) != int(used) or set(registers) != groups - {'cq6_chan'}:
        raise ValueError(f'{run}: occupancy')
    return [len(selected-rest), len(selected & rest), len(rest-selected),
            len(selected | rest), sum(registers.values()),
            *[registers[name+'_chan'] for name in PAIRS]]


if __name__ == '__main__':
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['name','exclusive','shared','outside','total','link_ff',*PAIRS])
    for name, run in zip(['net_auto','tx-depth'], map(Path, sys.argv[1:]), strict=True):
        out.writerow([name, *measure(run)])
