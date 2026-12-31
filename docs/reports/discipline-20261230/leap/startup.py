#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check acquisition over the entire split loop before and after the waiting mask."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

from replay import extract


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--intermediate', action='store_true',
                        help='require the pre-mask servo transient')
    args = parser.parse_args()
    exe = extract(args.top, args.work.resolve(), False)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['phase_ns', 'step_s', 'early_servo_cycles', 'early_network_cycles'])
    for phase in range(10):
        for step in (1, -1):
            proc = subprocess.run(['vvp', exe, f'+phase={phase}', '+li=0', '+ticks=25680',
                                   f'+startup={step}'], stdout=subprocess.PIPE, text=True, timeout=30)
            if proc.returncode:
                raise RuntimeError(proc.stdout)
            row, = [line for line in proc.stdout.splitlines() if line.startswith('STARTUP ')]
            local, network = map(int, row.split()[1:])
            previous = 1 if step > 0 else 7 + int(phase == 0)
            assert local == (previous if args.intermediate else 0) and not network, row
            writer.writerow([phase, step, local, network])


if __name__ == '__main__':
    main()
