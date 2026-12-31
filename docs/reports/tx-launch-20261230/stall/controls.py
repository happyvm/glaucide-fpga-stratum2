#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check v3 timing equivalence and reject three deliberately corrupted traces."""
import argparse
import csv
from pathlib import Path

from launch import OLD, inspect


def mutations(log):
    lines = log.read_text().splitlines()

    def verify():
        list(inspect(lines, ['s6', 's6'], {}, 'history', 100000))

    verify()
    # Corrupt only the first unicast frame, leaving the boot ARP untouched.
    for prefix, field, base, delta, reason in [
            ('X02 TAKE ', 2, 10, 100040, 'launch'),
            ('X02 CAP ', -1, 16, -172, 'bias'),
            ('PIN ', -1, 16, 3, 'pin')]:
        i = [k for k, s in enumerate(lines) if s.startswith(prefix)][1]
        original = lines[i]
        row = original.split()
        row[field] = format(int(row[field], base)+delta, 'x' if base == 16 else 'd')
        lines[i] = ' '.join(row)
        try:
            verify()
        except AssertionError as error:
            assert error.args and error.args[0][0] == reason, error
        else:
            raise AssertionError(('corruption undetected', reason))
        lines[i] = original


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('results', type=Path)
    args = parser.parse_args()
    with (OLD / 'stall.csv').open() as source, args.results.open() as measured:
        prior = list(csv.DictReader(source))
        current = [r for r in csv.DictReader(measured) if r['phase_ns'] == '8']
    assert len(prior) == len(current) == 24
    for a, b in zip(prior, current):
        for key in ('case', 'hold_ns', 'role', 'token', 'stop_ns', 'commit_ns',
                    'sfd_ns', 'latency_ns', 'reference_sfd_ns'):
            assert a[key] == b[key], (key, a, b)
        if b['role'] != 'xleave':
            assert a['t3_pin_ns'] == b['t3_pin_ns']
        else:
            assert abs(float(b['t3_pin_ns'])) <= 0.233
    for phase in ('8', '21'):
        mutations(args.work / phase / 'history-100000/run.log')
    print('PASS 24 reference rows and 6 rejected corruptions')


if __name__ == '__main__':
    main()
