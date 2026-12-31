#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolate the 80/90 ns cadence threshold on each of the four traffic classes."""
import argparse
import csv
from pathlib import Path
import sys
from replay_cases import build_v8, repeated
from deadline import check

TARGET = [1, 4, 8, 11]
PATTERNS = {
    'edge80': (TARGET, [1, 5, 9, 13], 20),
    'edge90': (TARGET, [1, 5, 9], 30),
}


def compare(current, baseline, case, phase):
    controls = list(repeated.inspect(baseline, case, phase))
    assert all(r['status'] == 'ok' for r in controls)
    for row in check(current, case, phase, controls):
        target = row['index'] in TARGET
        assert row['drift_cycles'] == ((8 if case == 'edge80' else 9) if target else 0)
        if target:
            yield row
        else:
            assert row['v8'] == 'ok' and abs(row['t3_pin_ns']) <= 100


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('v7', type=Path)
    parser.add_argument('v8', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    repeated.CASES.update(PATTERNS)
    work = args.work.resolve()
    writer = None
    inaccurate = unnecessary = 0
    for phase in (8, 21):
        folder = work/'v8'/str(phase)
        repeated.build(args.v7.resolve(), work/'v7'/str(phase), phase)
        build_v8(args.v8.resolve(), folder, phase)
        for case in PATTERNS:
            baseline = repeated.simulate(work/'v7'/str(phase), case)
            current = repeated.simulate(folder, case)
            for row in compare(current, baseline, case, phase):
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, list(row), lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
                exceeds = abs(row['internal_error_ns']) > 100
                inaccurate += (row['v8'] == 'ok' and exceeds)
                unnecessary += (row['v8'] == 'drop' and not exceeds)
            sys.stdout.flush()
    # Explicit non-regression limits for these known boundary failures.
    assert inaccurate <= 2 and unnecessary <= 5, (inaccurate, unnecessary)


if __name__ == '__main__':
    main()
