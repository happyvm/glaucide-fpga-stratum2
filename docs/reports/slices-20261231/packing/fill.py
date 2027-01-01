#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count physical register sites by fill level and control sets by clock."""
from collections import Counter
import csv
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'density'))
from measure_density import measure, number


def distribution(folder):
    groups = measure(folder)
    by_clock = Counter()
    for line in (folder/'controls.rpt').read_text().splitlines():
        fields = [x.strip() for x in line.split('|')]
        if len(fields) == 8 and fields[5].isdigit():
            by_clock[fields[1]] += 1
    clocks = ('clk_net', 'clk_sys', 'clk_25', 'clk_rx', 'clk_tx')
    if set(by_clock) != set(clocks) or sum(by_clock.values()) != groups[0]:
        raise ValueError(f'{folder}: clock groups')
    registers = Counter()
    with (folder/'sites.tsv').open() as stream:
        for cell in csv.DictReader(stream, delimiter='\t'):
            if cell['bel'].endswith('FF'):
                registers[cell['site']] += 1
    hist = Counter(registers.values())
    ff = number((folder/'route/reports/utilization.rpt').read_text(), 'Slice Registers')
    if (sum(registers.values()) != ff or max(hist) > 8 or
            len(registers) != groups[10] + groups[12]):
        raise ValueError(f'{folder}: FF count')
    return [*(by_clock[c] for c in clocks), ff, len(registers),
            *(hist[i] for i in range(1,9)), f'{ff/len(registers):.3f}']


if __name__ == '__main__':
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['name','net_sets','sys_sets','sync_sets','rx_sets','tx_sets','ff','sites_with_ff',
                  *(f'sites_{i}_ff' for i in range(1,9)), 'ff_per_register_site'])
    for path in map(Path, sys.argv[1:]):
        out.writerow([path.name, *distribution(path)])
