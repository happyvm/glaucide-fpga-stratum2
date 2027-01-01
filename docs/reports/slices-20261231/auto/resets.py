#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare routed reset families, cross-checking the least slack in path reports."""
from pathlib import Path
import csv
from decimal import Decimal
import re
import sys

FIELDS = ("domain", "drivers", "loads", "peak_loads", "setup_ns", "hold_ns")


def verify(folder):
    with (folder/'resets.csv').open() as stream:
        rows = list(csv.DictReader(stream))
    if [r['domain'] for r in rows] != ['sys', 'net', 'sync', 'root']:
        raise ValueError(f'{folder}: unexpected reset families')
    for row in rows:
        domain = row['domain']
        drivers, loads, peak = (int(row[k]) for k in ('drivers', 'loads', 'peak_loads'))
        if not (0 < drivers and 0 < peak <= loads <= peak*drivers):
            raise ValueError(f'{folder}: inconsistent loads {row}')
        slacks = [Decimal(row[k]) for k in ('setup_ns', 'hold_ns')]
        text = (folder/f'reset_{domain}.rpt').read_text()
        # Vivado -delay_type min_max returns the worst paths across both types.
        # The CSV comes from two independent get_timing_paths calls.
        reported = re.findall(r'^Slack \(MET\) :\s+([\d.]+)ns ', text, re.M)
        if (min(slacks) < 0 or not reported or min(map(Decimal, reported)) != min(slacks)
                or 'Slack (VIOLATED)' in text):
            raise ValueError(f'{folder}: timing mismatch {row}')
    return rows


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['profile', *FIELDS])
    for run in map(Path, sys.argv[1:]):
        for row in verify(run/'resets'):
            writer.writerow([run.name, *(row[field] for field in FIELDS)])
