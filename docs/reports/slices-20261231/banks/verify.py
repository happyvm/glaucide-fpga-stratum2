#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check both banks in each queue and count actual control replicas separately."""
from collections import Counter
import csv
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'memory'))
from prepare import WIDTHS


def check(names, width):
    expected = Counter(f'bank{i}_reg[{bit}]' for i in range(2) for bit in range(width))
    present = Counter(names)
    controls = present - expected
    if expected - present or len(present) != len(names):
        raise ValueError(f'missing or duplicate data registers: {expected - present}')
    counts = Counter()
    for name in controls:
        m = re.fullmatch(r'(front|head_v|tail_v)_reg(?:_rep\w*)?', name)
        if not m:
            raise ValueError(f'unexpected register {name}')
        counts[m[1]] += 1
    if len(counts) != 3:
        raise ValueError(counts)
    return width, width, counts['front'], counts['head_v'], counts['tail_v'], len(names)


def rows(work):
    for name, width in WIDTHS.items():
        path = work/'banks/mapped'/str(width)/'registers.txt'
        yield 'isolated', name, *check(path.read_text().splitlines(), width)
    path = work/'banks-inspect/registers.txt'
    registers = path.read_text().splitlines()
    for name, width in WIDTHS.items():
        prefix = f'u_top/core/{name}_chan/'
        names = [x.removeprefix(prefix) for x in registers if x.startswith(prefix)]
        yield 'routed', name, *check(names, width)


if __name__ == '__main__':
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['design','queue','bank0','bank1','front','head_valid','tail_valid','total_ff'])
    out.writerows(rows(Path(sys.argv[1])))
