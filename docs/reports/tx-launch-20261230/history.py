#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all archived X02 results under the launch-edge timestamp convention."""
from pathlib import Path
import csv
import sys

BASE = Path(__file__).resolve().parents[1] / 'xleave-20261230'


def records(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream))


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    root = Path(sys.argv[1])
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('suite count frames replies historical_hits min_capture_ns max_capture_ns'.split())
    for name in ('compact', 'full', 'mixed', 'age', 'reset'):
        old, cur = [records(folder / f'{name}.csv') for folder in (BASE, root)]
        assert len(old) == len(cur)
        for previous, row in zip(old, cur):
            expected = previous.copy()
            if name in ('compact', 'full', 'mixed'):
                for field in ('min_capture_ns', 'max_capture_ns'):
                    expected[field] = str(int(previous[field]) - 40)
            elif name == 'age' and not int(row['era_wrap']):
                # The original June boundary falls inside the new LI guard.
                # On ordinary days the fixture advances both endpoints together.
                for field in ('cookie', 'probe_t2'):
                    expected[field] = str(int(previous[field]) + (86400 << 32))
            assert row == expected, (name, previous, row)
        if name in ('age', 'reset'):
            out.writerow([name, len(cur), '', '', '', '', ''])
            continue
        totals = [sum(int(r[key]) for r in cur) for key in ('frames', 'server', 'hits')]
        out.writerow([name, len(cur), *totals, min(int(r['min_capture_ns']) for r in cur),
                      max(int(r['max_capture_ns']) for r in cur)])


if __name__ == '__main__':
    main()
