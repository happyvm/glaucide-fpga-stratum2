#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate the post-route STA, pin margins and the review inventory."""
from decimal import Decimal
from pathlib import Path
import csv
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'t3-path-20261231'))
from measure import one, require, report as route_metrics


def read(path):
    with path.open(newline='') as stream:
        return list(csv.DictReader(stream, delimiter='\t'))


def corners(report, mode):
    require('Design State : Routed' in report and
            re.findall(r'checking unconstrained_internal_endpoints \((\d+)\)', report)
            == ['0', '0'], mode)
    for model in ('Slow', 'Fast'):
        status = 'Yes' if mode in ('base', 'stress', model) else 'No'
        require(re.search(rf'^  {model} +{status} +{status} *$', report, re.M), model)
    row = one(r'^ +WNS\(ns\) +TNS\(ns\).*\n.*\n(.*)', report).split()
    require(len(row) == 12, mode)
    for i in (0, 4, 8):
        require(Decimal(row[i]) >= 0 and Decimal(row[i+1]) == 0 and
                int(row[i+2]) == 0 and int(row[i+3]) > 0, (mode, row))
    return list(map(Decimal, row[::4]))


def main(directory, *, r02=False):
    xdc = (directory/'routed.xdc').read_text().splitlines()
    for line in ['set_property CFGBVS VCCO [current_design]',
                 'set_property CONFIG_VOLTAGE 3.3 [current_design]',
                 'set_clock_uncertainty -hold 0.050 [get_clocks {clkout0_sys clkout1_25 clkout2_net}]']:
        require(xdc.count(line) == 1, line)
    drc = (directory/'electrical.rpt').read_text()
    rules = re.findall(r'^\| (\S+-\d+)\s*\| ([^|]+)\|[^|]*\|\s*(\d+)\s*\|', drc, re.M)
    expected = {'DPIP-1': 3, 'DPOP-1': 3, 'DPOP-2': 5}
    if r02:
        import runpy
        check = runpy.run_path(str(HERE.parent/'r02-20270101/diagnostics.py'))
        check['check_outputs'](drc)
        expected['RTSTAT-10'] = 1
        print('R02 only: RTSTAT-10, 642 internal diagnostic outputs without loads')
    require(len(rules) == len(expected) and all(sev.strip() == 'Warning' for _, sev, _ in rules) and
            {k: int(n) for k, _, n in rules} == expected, rules)
    results = {}
    for mode in ('base', 'Slow', 'Fast', 'stress'):
        results[mode] = corners((directory/f'{mode}.rpt').read_text(), mode)
        print(mode, *results[mode])
    require(results['base'] == list(map(min, results['Slow'], results['Fast'])), 'combined corners')
    for table, field in [('io', 'port'), ('dsp', 'cell')]:
        rows = read(directory/f'{table}.tsv')
        expected = {(r[field], r['analysis']) for r in read(HERE/f'{table}.tsv')}
        require(len(rows) == len(expected) and {(r[field], r['analysis']) for r in rows} == expected, table)
        for group in (['eth_rx', 'eth_tx'] if table == 'io' else ['u_top/']):
            for kind in ('max', 'min'):
                worst = min(Decimal(r['slack']) for r in rows
                            if r['analysis'] == kind and r[field].startswith(group))
                require(worst >= 0, (table, group, kind))
                print(table, group, kind, worst)
    for side, n, delay in [('rx', 6, '31.000'), ('tx', 5, '-1.000')]:
        report = (directory/f'{side}.rpt').read_text()
        slacks = re.findall(r'^Slack \(MET\) :\s*([0-9.]+)ns', report, re.M)
        require(len(slacks) == n and len(re.findall(r'Delay: +'+re.escape(delay)+'ns', report)) == n, side)
        print('stress', side, min(map(Decimal, slacks)))
    def endpoints(path):
        return sorted((r['analysis'],r['source'],r['target'],r['to']) for r in read(path))
    require(endpoints(HERE/'cross.tsv') == endpoints(directory/'cross.tsv'), 'review excluded endpoints')
    routed = directory.parent/'route'
    paths = directory.parent/'paths'
    regs = {r['name']: r['location'] for r in read(routed/'reports/gray_registers.tsv')}
    for domain in ('lock', 'rx', 'tx'):
        for stage in ('pending', 'local_reset'):
            sites = {regs[f'u_reset/u_{domain}/{stage}_reg[{i}]'] for i in range(2)}
            require(len(sites) == 1 and next(iter(sites)).startswith('SLICE_'), (domain, stage))
    details = (routed/'reports/cdc_details.rpt').read_text()
    rules = re.findall(r'^(CDC-\d+) +\w+ +(\d+) ', details, re.M)
    require(rules == [('CDC-3', '15'), ('CDC-6', '8'), ('CDC-9', '4'),
                      ('CDC-15', '11'), ('CDC-26', '1')], rules)
    skews = [Decimal(r[-1]) for r in route_metrics(routed, paths) if r[0].startswith('skew_')]
    # One period of the fastest clock is a conservative screening threshold.
    delays = [Decimal(r['data']) for r in read(directory/'cross.tsv')
              if r['analysis'] == 'max' and r['source'] and r['target']]
    require(len(skews) == 11 and len(delays) == 82 and max(skews + delays) < 10, 'CDC')
    print('CDC max skew and data', max(skews), max(delays))
    require((directory/'arty_sfd.bit').stat().st_size > 0, 'bitstream')
    print('PASS')


if __name__ == '__main__':
    require(sys.argv[2:] in ([], ['--r02']), 'expected directory [--r02]')
    main(Path(sys.argv[1]), r02=sys.argv[2:] == ['--r02'])
