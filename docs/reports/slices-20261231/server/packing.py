#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count disjoint slice classes and separately measure server placement."""
import csv
from pathlib import Path
import re
import sys


def measure(path):
    all_sites, logic, regs, server, other = (set() for _ in range(5))
    with (path/'sites.tsv').open() as stream:
        for row in csv.DictReader(stream, delimiter='\t'):
            site = row['site']
            all_sites.add(site)
            (server if row['owner'] == 'server' else other).add(site)
            if row['bel'].endswith('LUT'):
                logic.add(site)
            if row['bel'].endswith('FF'):
                regs.add(site)
    reports = path/'route/reports'
    util = (reports/'utilization.rpt').read_text()
    total, = re.findall(r'^\| Slice +\| +(\d+) +\|', util, re.M)
    if len(all_sites) != int(total) or not server:
        raise ValueError('site attribution')
    rows = (reports/'utilization_hier.rpt').read_text().splitlines()
    row, = [line.split('|') for line in rows if ' arty_top_core_server ' in line]
    return [len(logic & regs), len(logic-regs), len(regs-logic), len(all_sites-logic-regs),
            len(all_sites), int(row[3]), int(row[7]), len(server-other), len(server & other),
            len(other-server)]


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['variant','lut_ff','lut_no_ff','ff_no_lut','other','total','server_lut','server_ff',
                     'only_server','server_plus_other','outside_server'])
    for name, folder in zip(['reference','writes','shared'], map(Path, sys.argv[1:]), strict=True):
        writer.writerow([name, *measure(folder)])
