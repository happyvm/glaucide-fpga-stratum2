#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all four jitter banks and count sites shared with other cells."""
from collections import Counter
import csv
from pathlib import Path
import re
import sys


def rows(path):
    with path.open() as stream:
        yield from csv.DictReader(stream, delimiter='\t')


def report(label, registers, sites, bank, width):
    occupied = Counter(r['site'] for r in rows(sites))
    bits = Counter()
    cells = Counter()
    for r in rows(registers):
        m = re.fullmatch(r'u_top/core/sync/engine/selection/((?:jit|jcode)\d)_reg\[(\d+)\]', r['name'])
        if m:
            bits[m[1], int(m[2])] += 1
            cells[r['site']] += 1
    expected = Counter((f'{bank}{i}', bit) for i in range(4) for bit in range(width))
    if bits != expected or cells - occupied:
        raise ValueError((bits - expected, expected - bits, cells - occupied))
    print(label, bank, width, sum(bits.values()), len(cells),
          sum(cells[s] == occupied[s] for s in cells), sep=',')


if __name__ == '__main__':
    before, base, after, trial = map(Path, sys.argv[1:])
    print('variant,bank,bits_per_peer,ff,sites,sites_with_only_these_ff')
    report('reference', before, base, 'jit', 64)
    report('jitter', after, trial, 'jcode', 35)
