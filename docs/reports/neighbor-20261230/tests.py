#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check each named test once in its own Rust suite, independently of test order."""
import csv
from collections import Counter
from pathlib import Path
import re
import sys


def check(log, matrix, count):
    with matrix.open() as stream:
        rows = list(csv.DictReader(stream))
    expected = {(row['suite'], row['test']) for row in rows}
    if len(rows) != count or len(expected) != count or any(row['result'] != 'ok' for row in rows):
        raise SystemExit('Invalid test list')
    hits = Counter()
    suite = ''
    for line in log.read_text().splitlines():
        match = re.match(r'\s+Running tests/(\w+)\.rs ', line)
        if match:
            suite = match[1]
        match = re.fullmatch(r'test (\S+) \.\.\. ok', line)
        if match:
            hits[suite, match[1]] += 1
    missing = sorted(key for key in expected if hits[key] != 1)
    if missing:
        raise SystemExit(f'Expected exactly one success for each of {missing}')
    print(f'{matrix.name}: {len(expected)} named tests passed')


if __name__ == '__main__':
    if len(sys.argv) == 2:
        check(Path(sys.argv[1]), Path(__file__).with_suffix('.csv'), 38)
    elif len(sys.argv) == 4:
        check(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
    else:
        raise SystemExit('usage: tests.py LOG [MATRIX COUNT]')
