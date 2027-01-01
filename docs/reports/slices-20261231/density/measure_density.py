#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare routed control-set reports with disjoint physical slice counts."""
import csv
from pathlib import Path
import re
import sys


def number(text, title):
    values = set(re.findall(r'^\|\s*' + re.escape(title) + r'\s*\|\s*(\d+)\s*\|', text, re.M))
    if len(values) != 1:
        raise ValueError(f'expected unique value for {title}')
    return int(values.pop())


def measure(path):
    util = (path/'route/reports/utilization.rpt').read_text()
    report = (path/'controls.rpt').read_text()
    total = number(report, 'Total control sets')
    low = number(report, '>= 0 to < 4')
    minimum = number(report, 'Minimum number of control sets')
    synth = number(report, 'Addition due to synthesis replication')
    phys = number(report, 'Addition due to physical synthesis replication')
    unused = number(report, 'Unused register locations in slices containing registers')
    if total != minimum + synth + phys or total != number(util, 'Unique Control Sets'):
        raise ValueError('control set totals')
    groups = []
    for line in report.splitlines():
        fields = [x.strip() for x in line.split('|')]
        if len(fields) == 8 and fields[5].isdigit():
            groups.append((fields[1], fields[3], int(fields[5])))
    if len(groups) != total or sum(n < 4 for _, _, n in groups) != low:
        raise ValueError('detailed control inventory')
    reset = []
    # The LUTRAM UART synthesis names SYS after the driver instead of rst.
    for domain, signal in [('sys', r'(?:rst|reset_sys_q_reg_0\[0\])'), ('net', 'rst_net')]:
        pattern = rf'u_reset/{signal}(?:_repN(?:_\d+)?)?'
        lines = [pin for clk, pin, _ in groups if clk == 'clk_'+domain and re.fullmatch(pattern, pin)]
        if not lines:
            raise ValueError(f'missing reset groups: {domain}')
        reset.extend((len(set(lines)), len(lines)))
    all_sites, luts, ffs = set(), set(), set()
    with (path/'sites.tsv').open() as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            site = row['site']
            all_sites.add(site)
            if row['bel'].endswith('LUT'):
                luts.add(site)
            if row['bel'].endswith('FF'):
                ffs.add(site)
    if len(all_sites) != number(util, 'Slice'):
        raise ValueError('site count')
    return [total, minimum, synth, phys, low, unused, *reset, len(luts & ffs), len(luts-ffs),
            len(ffs-luts), len(all_sites-luts-ffs), len(all_sites)]


if __name__ == '__main__':
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['name','control_sets','minimum','synth_replication','phys_replication',
                  'fanout_below_4','unused_registers_in_register_slices','sys_reset_nets',
                  'sys_reset_sets','net_reset_nets','net_reset_sets','lut_ff','lut_no_ff',
                  'ff_no_lut','other','slices'])
    for folder in map(Path, sys.argv[1:]):
        out.writerow([folder.name, *measure(folder)])
