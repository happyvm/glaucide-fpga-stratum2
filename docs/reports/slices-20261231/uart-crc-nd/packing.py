#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Attribute placement differences to the containing units and other sites."""
from pathlib import Path
import argparse
import csv
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from occupancy import summarize

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--uart-auto', action='store_true', help='compare the two UARTs on net_auto')
mode.add_argument('--uart', action='store_true', help='compare the two reset profiles for each UART')
parser.add_argument('paths', nargs='+', type=Path)
args = parser.parse_args()
names = (['reference-region', 'reference-force128', 'uart-region', 'uart-force128']
         if args.uart else ['reference', 'uart', 'fcs', 'icmp6'])

if args.uart_auto:
    names = ['net_auto', 'uart_auto']
if len(args.paths) != len(names):
    parser.error(f'expected {len(names)} run directories')

writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['trial','unit','slices','touch','exclusive','shared','outside','lut','lutram','ff','carry4'])
for name, run in zip(names, args.paths, strict=True):
    reports = run/'route/reports'
    groups = summarize(run/'sites.tsv', reports/'utilization.rpt', True)
    with (run/'sites.tsv').open() as stream:
        cells = list(csv.DictReader(stream, delimiter='\t'))
    count = len({c['site'] for c in cells})
    rows = [[s.strip() for s in line.split('|')]
            for line in (reports/'utilization_hier.rpt').read_text().splitlines()]
    for kind, owner, unit in [('uart','debug_uart','arty_debug_uart'), ('fcs','eth_tx','arty_top_core_eth_tx'),
                              ('icmp6','icmp6','arty_top_core_icmp6')]:
        if (args.uart or args.uart_auto) and kind != 'uart':
            continue
        if not (args.uart or args.uart_auto) and name not in ('reference',kind):
            continue
        group = groups[owner]
        touch, own = group['touch'], group['exclusive']
        row, = [r for r in rows if len(r)>7 and r[2]==unit]
        carry = sum(c['owner']==owner and c['bel'].endswith('.CARRY4') for c in cells)
        writer.writerow([name, owner, count, touch, own, touch-own, count-touch, row[3], row[5], row[7], carry])
        if kind == 'fcs':
            sub, = [r for r in rows if len(r)>7 and r[2]=='arty_top_core_eth_tx_fcs']
            writer.writerow([name,'eth_tx/fcs',count,'','','','',sub[3],sub[5],sub[7],''])
