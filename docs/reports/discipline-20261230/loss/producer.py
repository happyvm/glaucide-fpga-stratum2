#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise all entry paths to S_MISS using the generated client without register forcing."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
CASES = ['timeout', 'unsynced', 'rate', 'deny', 'rstr', 'dead', 'resolution']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('--before', action='store_true', help='check the untagged loss interface')
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['case', 'peer', 'stall', 'expected_tag', 'live_epoch', 'losses', 'timeouts',
                     'unusable', 'kods', 'disabled', 'exhausted_lookup', 'lookup_failures'])
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        flags = ['-DBASELINE'] if args.before else []
        subprocess.run(['iverilog', '-g2012', *flags, '-s', 'producer', '-o', 'sim',
                        args.rtl.resolve(), HERE / 'producer.sv'], check=True, cwd=work)
        for index, scenario in enumerate(CASES):
            for peer in range(4):
                for stall in [0, 1, 21]:
                    args_sim = ['vvp', 'sim', f'+kind={index}', f'+peer={peer}', f'+hold={stall}']
                    proc = subprocess.run(args_sim, cwd=work, text=True, timeout=5,
                                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                    if proc.returncode:
                        raise RuntimeError(f'{args_sim}\n{proc.stdout}')
                    line, = [line for line in proc.stdout.splitlines() if line.startswith("PASS ")]
                    numbers = list(map(int, line.split()[1:]))
                    tag = 0x4102 if index >= 5 else 0x4100
                    assert numbers[:5] == [index, peer, stall, tag, tag + min(2, stall)], line
                    writer.writerow([scenario, *numbers[1:]])


if __name__ == '__main__':
    main()
