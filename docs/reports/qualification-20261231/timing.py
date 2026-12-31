#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the compact SFD report set. Refuse changes that need human review."""
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 't3-path-20261231'))
from measure import report, require

PERIODS = dict(clkout0_sys=10, clkout2_net=20, clkout1_25=40,
               clk_100=10, eth_ref_clk_fwd=40, eth_rx_clk=40, eth_tx_clk=40, mmcm_fb=10)
EXPECTED = {'False Path': (3, 5, 5), 'Clock Groups': (2, 74, 74), 'Multicycle Path': (0, 0, 0),
            'Max Delay': (0, 0, 0), 'Max Delay DPO': (0, 0, 0), 'Min Delay': (0, 0, 0)}


def verify(timing, exceptions, ignored, checks, drc, methodology):
    clocks = re.findall(r'^\s*(\w+)\s+\{[0-9. ]+\}\s+([0-9.]+)\s+([0-9.]+)\s*$', timing, re.M)
    require(len(clocks) == len(PERIODS), 'clock count')
    require({c: (float(p), float(f)) for c, p, f in clocks} ==
            {c: (p, 1000/p) for c, p in PERIODS.items()}, 'clock periods')
    for clock in ('clkout0_sys', 'clkout2_net', 'clkout1_25'):
        blocks = [b for b in re.split(r'^  Path Group:\s+', timing, flags=re.M)[1:]
                  if b.split()[0] == clock and re.search(r'^  Path Type:\s+Hold ', b, re.M)]
        require(len(blocks) == 3, 'hold paths ' + clock)
        for b in blocks:
            require(re.findall(r'User Uncertainty\s+\(UU\):\s+(\S+)', b) == ['0.050ns'],
                    'hold uncertainty ' + clock)
    items = re.findall(r'^([A-Za-z ]+?) +([0-9]+) +([0-9]+) +([0-9]+) *$', exceptions, re.M)
    require(len(items) == len(EXPECTED) and
            {name: tuple(map(int, vals)) for name, *vals in items} == EXPECTED, 'exceptions')
    pairs = re.findall(r'^\d+ .+$', ignored, re.M)
    require(len(pairs) == 6 and all(row.rstrip().endswith('Non-existent path') for row in pairs),
            'ignored constraints')
    groups = re.findall(r'^\d+\. checking (\w+) \((\d+)\)', checks, re.M)
    require(len(set(groups)) == 12 and {k: v for k, v in groups if v != '0'} ==
            {'no_input_delay': '1', 'no_output_delay': '5'}, 'timing checks')
    ports = re.findall(r'^[a-z]\w*$', checks, re.M)
    require(sorted(ports) == sorted('eth_mdio eth_mdio eth_rstn eth_mdc debug_uart_tx eth_ref_clk'.split()),
            'ports')
    for text, expected in [(drc, {'CFGBVS-1': 1, 'DPIP-1': 3, 'DPOP-1': 3, 'DPOP-2': 5}),
                           (methodology, {'PDRC-190': 3, 'SYNTH-6': 57, 'SYNTH-10': 4, 'TIMING-28': 3})]:
        rows = re.findall(r'^\| (\S+-\d+)\s*\| ([^|]+)\|[^|]*\|\s*(\d+)\s*\|', text, re.M)
        require(len(rows) == len(expected) and all(sev.strip() == 'Warning' for _, sev, _ in rows)
                and {k: int(n) for k, _, n in rows} == expected, 'DRC or methodology drift')
    for domain in ('lock', 'rx', 'tx'):
        line, = [line for line in methodology.splitlines() if f'u_reset/u_{domain}/pending_reg[1]' in line]
        require(f'u_reset/u_{domain}/local_reset_reg[0]' in line, 'reset pairing')


def main(route, paths):
    metrics = {row[0]: row[1] for row in report(route, paths)}
    folder = route / 'reports'
    texts = [f.read_text() for f in (folder/'timing_hold50.rpt', paths/'exceptions.rpt',
             paths/'ignored.rpt', paths/'check.rpt', folder/'bitstream_checks.rpt', paths/'methodology.rpt')]
    verify(*texts)
    for i, original, changed in (
        (0, '0.050ns', '0.000ns'), (0, '100.000', '90.000'), (1, 'False Path', 'New Path'),
        (2, 'Non-existent path', 'Unknown'), (3, 'eth_rstn', 'unexpected'),
        (4, 'DPIP-1', 'NEW-9'), (5, 'PDRC-190', 'NEW-1')):
        variant = texts.copy()
        variant[i] = texts[i].replace(original, changed)
        try:
            verify(*variant)
        except ValueError:
            continue
        raise RuntimeError(f'unnoticed drift in {original}')
    print('PASS 8 clocks, 9 hold paths, exceptions, 12 DRC and 67 methodology warnings, 7 controls')
    print(*(f'{key}={metrics[key]}' for key in ('nets', 'setup', 'hold', 'cdc_safe')))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
