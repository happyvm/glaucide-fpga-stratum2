#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolate early reservation and the wire-time correction on temporary RTL."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    rtl = args.rtl.read_text()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('variant request mode reply latency_ns t3_error_ns'.split())
    for name, old, new in [
        ('schedule_only', 'assign reserve = held;', "assign reserve = 1'b0;"),
        ('reserve_only', "+ {{32{1'b0}}, extra});", "+ 64'd0);"),
        ('both', '', ''),
    ]:
        if old and rtl.count(old) != 1:
            raise ValueError(f'{name} has no unique replacement')
        test = args.work / f'{name}.v'
        test.write_text(rtl.replace(old, new))
        run = subprocess.run([sys.executable, HERE / 'mix.py', test, args.work / name,
                              '--cases', 'cross'], stdout=subprocess.PIPE, text=True, check=True)
        rows = list(csv.DictReader(run.stdout.splitlines()))
        assert len(rows) == 9
        for row in rows:
            writer.writerow([name, *(row[field] for field in
                            'request token reply latency_ns t3_error_ns'.split())])
        cmac = [row for row in rows if row['token'].startswith('s')]
        assert len(cmac) == 2
        for row in cmac:
            assert (int(row['latency_ns']) > 200000) == (name == 'schedule_only')
            assert (abs(float(row['t3_error_ns'])) <= 100) == (name == 'both')
        sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    main()
