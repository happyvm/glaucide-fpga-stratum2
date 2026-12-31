#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Keep all pin observations fixed and report precisely which internal dates moved."""
import csv
from decimal import Decimal
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parents[2] / 'tx-latency-20261230'
CASES = (
    ('grants', 'grants.csv', 62),
    ('mix', 'mix/after.csv', 95),
    ('drift', 'mix/drift.csv', 96),
    ('up', 'up/v3.csv', 26),
    ('edge', 'up/v3-edge.csv', 4),
    ('shift', 'up/v3-phase19.csv', 2),
)
TIMESTAMPS = {'t1_pin_ns', 't3_error_ns'}
INTERNAL = {'poll_grant_minus_t3_ns', 'server_grant_minus_t3_ns',
            'poll_body_minus_prediction_ns', 'poll_commit_minus_server_ns'}


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    root = Path(sys.argv[1])
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('case records samples max_abs_error_ns field changed min_delta max_delta'.split())
    for name, old, size in CASES:
        ref, cur = read(BASE/old), read(root/(name+'.csv'))
        assert len(ref) == len(cur) == size
        allowed = set(TIMESTAMPS)
        if name == 'grants':
            allowed = {'next_echo_ip', 'next_echo_eth', 'wait_eth'}
        if name in ('up', 'edge', 'shift'):
            allowed |= INTERNAL
        err = 't3_error' if name == 'grants' else 't3_error_ns'
        errors = [abs(Decimal(row[err])) for row in cur if row[err]]
        assert max(errors) <= 100
        assert list(ref[0]) == list(cur[0])
        for key in ref[0]:
            diff = [Decimal(b[key])-Decimal(a[key]) for a, b in zip(ref, cur, strict=True)
                    if a[key] != b[key]]
            if not diff:
                continue
            assert key in allowed, (name, key)
            if key in TIMESTAMPS:
                assert max(map(abs, diff)) <= Decimal('0.233')
            out.writerow([name, size, len(errors), max(errors), key, len(diff), min(diff), max(diff)])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
