#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Record one limiting setup path per routed design for the comparison."""
import csv
from decimal import Decimal
from pathlib import Path
import re
import sys


def limiting(run):
    report = (run/'route/reports/timing_hold50.rpt').read_text()
    expected, = re.findall(r'^max slack ([\d.]+) ns$', (run/'route.log').read_text(), re.M)
    blocks = re.split(r'^Slack \(MET\) :\s+', report, flags=re.M)[1:]
    setups = [b for b in blocks if b.startswith(expected+'ns ') and
              re.search(r'^  Path Type:\s+Setup ', b, re.M)]
    if not setups:
        raise ValueError(f'{run}: missing worst setup path')
    path = setups[0]
    start, end = re.findall(r'^  (?:Source|Destination):\s+(\S+)', path, re.M)
    total, logic, route = re.search(
        r'Data Path Delay:\s+([\d.]+)ns\s+\(logic\s+([\d.]+)ns .*?route\s+([\d.]+)ns', path).groups()
    if abs(Decimal(total) - Decimal(logic) - Decimal(route)) > Decimal('0.001'):
        raise ValueError(f'{run}: inconsistent delays')
    return run.name, expected, start, end, total, logic, route


if __name__ == '__main__':
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['profile', 'setup_ns', 'from', 'to', 'total_ns', 'logic_ns', 'route_ns'])
    for run in map(Path, sys.argv[1:]):
        out.writerow(limiting(run))
