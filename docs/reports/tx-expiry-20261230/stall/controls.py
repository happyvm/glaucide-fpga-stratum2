#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative controls on copied pin and transaction traces, no simulation."""
import argparse
from pathlib import Path

from positions import HOLD, validate


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('v4', type=Path)
    parser.add_argument('v5', type=Path)
    args = parser.parse_args()
    name = f'21-{HOLD}.log'
    old = (args.v4 / name).read_text().splitlines()
    current = (args.v5 / name).read_text().splitlines()
    validate(old, 21, HOLD, False)
    validate(current, 21, HOLD, True)

    def rejected(description, trace):
        try:
            validate(trace, 21, HOLD, True)
        except AssertionError:
            print('PASS', description)
            return
        raise AssertionError(('accepted bad trace', description))

    # Substitute a complete, checksum-valid but expired reply on the pins.
    rejected('stale valid frame', [x for x in current if not x.startswith('TX ')]
             + [x for x in old if x.startswith('TX ')])
    # Suppress the final probe symbol while preserving all store events.
    last = max(i for i, x in enumerate(current) if x.startswith('TX '))
    rejected('missing probe nibble', current[:last]+current[last+1:])
    # Simulate the wrong cookie being retired, or an unexpected confirmation.
    i, = (i for i, x in enumerate(current) if x.startswith('X02 DROP '))
    bad = current.copy()
    row = bad[i].split()
    row[-1] = f'{int(row[-1], 16)^1:x}'
    bad[i] = ' '.join(row)
    rejected('swapped cookie', bad)
    confirmation = [x for x in old if x.startswith('X02 SEND ')][1]
    rejected('late confirmation', current+[confirmation])


if __name__ == '__main__':
    main()
