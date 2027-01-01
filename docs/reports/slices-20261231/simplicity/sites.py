#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count sites in the current placement only. Do not extrapolate slice deltas."""
from collections import Counter
import csv
from pathlib import Path
import re
import sys


def rows(path):
    with path.open() as stream:
        yield from csv.DictReader(stream, delimiter='\t')


def report(registers, sites):
    total = Counter(r['site'] for r in rows(sites))
    data = [(r['name'].removeprefix('u_top/core/'), r['site'])
            for r in rows(registers) if r['primitive'].startswith('FD')]
    print('group,ff,sites,sites_with_only_these_ff')
    for label, pattern, first, last, words in [
        ('selector_jitter', 'sync/engine/selection/jit[0-3]', 0, 63, 4),
        ('selector_jitter_upper', 'sync/engine/selection/jit[0-3]', 34, 63, 4),
        ('stats_jitter_upper', 'sync/engine/st_chan/(?:head|tail)', 178+34, 241, 2),
        ('filter_jsum', 'sync/engine/filter/jsum', 0, 79, 1),
        ('filter_macc', 'sync/engine/filter/macc', 0, 79, 1),
        ('udp_hi', 'udp[46]_tx/hi', 0, 7, 0),
    ]:
        selected = Counter()
        for name, site in data:
            match = re.fullmatch(pattern + r'_reg\[(\d+)\]', name)
            if match and first <= int(match[1]) <= last:
                selected[site] += 1
        if sum(selected.values()) != words*(last-first+1) or selected - total:
            raise ValueError(label)
        print(label, sum(selected.values()), len(selected),
              sum(total[s] == selected[s] for s in selected), sep=',')


if __name__ == '__main__':
    report(*map(Path, sys.argv[1:]))
