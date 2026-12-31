#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Export routed timing and utilization without publishing the raw project."""
import argparse
import csv
from decimal import Decimal
from pathlib import Path
import re
import sys


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def one(pattern, text):
    matches = sorted(set(re.findall(pattern, text, re.M)))
    require(len(matches) == 1, (pattern, len(matches)))
    return matches[0]


def report(routed, paths):
    folder = routed / 'reports'
    timing = (folder / 'timing_hold50.rpt').read_text()
    require('Design State : Routed' in timing and
            'checking unconstrained_internal_endpoints (0)' in timing, routed)
    require('Clock Uncertainty:      0.050ns' in timing, 'missing internal hold uncertainty')
    route = (folder / 'route_status.rpt').read_text()
    counts = [int(one(r'# of ' + key + r'\.+\s*:\s*(\d+)', route))
              for key in ('routable nets', 'fully routed nets', 'nets with routing errors')]
    require(counts[0] == counts[1] > 0 and not counts[2], counts)
    yield ['nets', counts[1]]
    util = (folder / 'utilization.rpt').read_text()
    for key in ('Slice LUTs', 'Slice Registers', 'Slice', 'Block RAM Tile', 'DSPs'):
        yield [key, one(r'^\|\s*' + key + r'\s*\|\s*([0-9.]+)\s*\|', util)]
    row = one(r'^ +WNS\(ns\) +TNS\(ns\).*\n.*\n(.*)', timing).split()
    require(len(row) == 12, row)
    for i, label in enumerate(('setup', 'hold', 'pulse_width')):
        slack, total, failures, count = row[i*4:i*4+4]
        require(Decimal(slack) >= 0 and Decimal(total) == 0 and int(failures) == 0 and int(count) > 0, row)
        yield [label, slack]
    for group in ('all_t3', 'estimate', 'fcs', 'metadata', 'reset_lock', 'reset_rx', 'reset_tx'):
        for delay in ('max', 'min'):
            file = paths / f'{group}_{delay}.tsv'
            with file.open() as stream:
                records = list(csv.DictReader(stream, delimiter='\t'))
            pins = {r['to'] for r in records}
            require(len(pins) == len(records) > 0, file)
            require(all(pin.endswith('/D') for pin in pins), file)
            if group.startswith('reset_'):
                require(len(records) == 1, file)
            if group in ('all_t3', 'estimate', 'fcs'):
                require(len(records) == 64, file)
            if group == 'metadata':
                require(len(records) == 195, file)
                require(any(pin.endswith('/head_reg[64]/D') for pin in pins), file)
            worst = min(records, key=lambda r: Decimal(r['slack_ns']))
            require(Decimal(worst['slack_ns']) >= 0, file)
            yield [f'{group}_{delay}', worst['slack_ns'], len(pins),
                   worst['data_ns'], worst['from'], worst['to']]
    cdc = (folder / 'cdc_summary.rpt').read_text()
    rows = [list(map(int, line.split()[-5:])) for line in cdc.splitlines()
            if line.startswith(('Info ', 'Warning ', 'Critical '))]
    require(len(rows) == 13, 'unexpected CDC clock pairs')
    total, safe, unsafe, unknown, missing = map(sum, zip(*rows))
    require(total == safe > 0 and not (unsafe or unknown or missing), 'review CDC report')
    yield ['cdc_safe', safe]
    with (paths / 'buses.tsv').open() as stream:
        groups = list(csv.DictReader(stream, delimiter='\t'))
    summary = (paths / 'buses.rpt').read_text().split('1. Bus Skew Report Summary')[-1]
    summary = summary.split('2. Bus Skew Report Per Constraint')[0]
    values = re.findall(r'^\s*(?:Fast|Slow)\s+10\.000\s+([0-9.]+)\s+[0-9.-]+\s*$', summary, re.M)
    require(len(values) == len(groups) == 11, 'unexpected bus count')
    for group, value in zip(groups, values):
        require(Decimal(value) <= 10, group)
        yield ['skew_' + group['bus'], '', group['width'], '', '', '', value]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('route', type=Path)
    parser.add_argument('paths', type=Path)
    args = parser.parse_args()
    rows = list(report(args.route, args.paths))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['metric', 'count_or_slack_ns', 'endpoints', 'data_ns', 'from', 'to', 'skew_ns'])
    for row in rows:
        out.writerow(row + [''] * (7 - len(row)))


if __name__ == '__main__':
    main()
