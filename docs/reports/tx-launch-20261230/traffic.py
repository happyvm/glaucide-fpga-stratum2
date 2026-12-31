#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare every traffic column against the prior candidate and report timing."""
import csv
from decimal import Decimal
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[1] / 'tx-latency-20261230'
CASES = (
    ('grants', 'grants.csv', 62),
    ('mix', 'mix/after.csv', 95),
    ('drift', 'mix/drift.csv', 96),
    ('up', 'up/v3.csv', 26),
    ('edge', 'up/v3-edge.csv', 4),
    ('shift', 'up/v3-phase19.csv', 2),
)


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    root = Path(sys.argv[1])
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('case rows t3_samples min_t3_error_ns max_t3_error_ns changed_t3 changed_t1 max_delta_ns'.split())
    for name, old, size in CASES:
        ref, cur = read(BASE / old), read(root / (name + '.csv'))
        assert len(ref) == len(cur) == size
        delta = []
        changed = {'t1_pin_ns': 0, 't3_error_ns': 0}
        for i, (a, b) in enumerate(zip(ref, cur)):
            assert list(a) == list(b)
            for key, value in a.items():
                if b[key] == value:
                    continue
                assert key in changed, (name, i, key, value, b[key])
                diff = abs(Decimal(b[key]) - Decimal(value))
                # One NTP unit, rounded to the CSV resolution.
                assert diff <= Decimal('0.233'), (name, i, key, diff)
                changed[key] += 1
                delta.append(diff)
        field = 't3_error' if name == 'grants' else 't3_error_ns'
        errors = [Decimal(r[field]) for r in cur if r[field]]
        assert max(map(abs, errors)) <= 100
        out.writerow([name, size, len(errors), min(errors), max(errors),
                      changed['t3_error_ns'], changed['t1_pin_ns'], max(delta, default=0)])


if __name__ == '__main__':
    main()
