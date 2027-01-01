#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare two netlists on identical placement envelopes, counting physical sites."""
import csv
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
SL = HERE.parents[1]
for folder in (SL.parent/'t3-path-20261231', SL/'auto', SL/'packing', HERE.parent):
    sys.path.insert(0, str(folder))
import fill
import packing
import paths
import resets
from measure import one, report, require

TOTAL = 15850
TARGET = 12680


def check_run(run, kind, bottom):
    manifest = SL/('selection' if kind == 'reference' else 'tx-depth')/'input.sha256'
    expected = one(r'^(\w+)  synth/post_synth\.dcp$', manifest.read_text())
    require((run/'input.sha256').read_text().split()[0] == expected, run)
    log = (run/'route.log').read_text().splitlines()
    commands = [s for s in log if re.match(r'^Command: (?:opt|place|phys_opt|route)_design\b', s)]
    require(commands == ['Command: opt_design -directive ExploreArea',
                         'Command: place_design -directive AltSpreadLogic_high',
                         'Command: phys_opt_design -directive Explore', 'Command: route_design'], commands)
    for line in ['# set_param general.maxThreads 2', '# set_clock_uncertainty -hold 0.050 $clocks',
                 'Reset experiment sys 64 -> 64 on u_reset/rst mode=CLOCK_REGION',
                 'Reset experiment net 128 ->  on u_reset/rst_net mode=']:
        require(line in log, (run, line))
    blocked = 82*bottom
    util = (run/'route/reports/utilization.rpt').read_text()
    used, prohibited, available = map(int, one(
        r'^\| Slice +\| +(\d+) +\| +0 +\| +(\d+) +\| +(\d+) +\|', util))
    require((prohibited, available) == (blocked, TOTAL-blocked) and used <= available, run)
    if bottom:
        require('Reset experiment root on u_reset/startup_hold mode=CLOCK_REGION' in log, run)
    floors = [s for s in log if s.startswith('Density floor ')]
    require(floors == ([f'Density floor Y{bottom}: {blocked} prohibited, {TOTAL-blocked} available']
                       if bottom else []), floors)
    require((run/'signoff.txt').read_text().splitlines()[-1] == 'PASS', run)
    return {row[0]: row[1] for row in report(run/'route', run/'paths')}


def check_release(run, bottom, metrics):
    dest = run/'released'
    with (dest/'release.csv').open() as stream:
        row, = csv.DictReader(stream)
    require(list(row.values()) == [str(bottom), metrics['Slice'], str(82*bottom), '0',
                                  metrics['setup'], metrics['hold']], row)
    util = (dest/'utilization.rpt').read_text()
    require(one(r'^\| Slice +\| +(\d+) +\| +0 +\| +0 +\| +15850 +\|', util) == metrics['Slice'], run)
    status = (dest/'route_status.rpt').read_text()
    for label, count in [('fully routed nets', metrics['nets']), ('routable nets', metrics['nets']),
                         ('nets with routing errors', '0')]:
        require(one(r'# of '+label+r'\.+\s*:\s*(\d+)', status) == str(count), (run, label, count))
    timing = (dest/'timing.rpt').read_text()
    slacks = one(r'^ +WNS\(ns\) +TNS\(ns\).*\n.*\n(.*)', timing).split()
    require(slacks[::4] == [metrics[k] for k in ('setup','hold','pulse_width')], slacks)
    def drc(path):
        return [s for s in path.read_text().splitlines() if re.match(r'^\| [A-Z]+-\d+ +\|', s)]
    require(drc(dest/'drc.rpt') == drc(run/'route/reports/bitstream_checks.rpt') != [], run)


def main(ref, reduced, work, dest):
    tables = {
        'comparison': [['design','rows','excluded','available','occupied','unused_inside',
                        'physical_pct','available_pct','delta_net_auto','delta_same_design',
                        'delta_target','lut','ff','bram36','dsp','control_sets','setup_ns','hold_ns']],
        'packing': [['design','rows','lut_ff','lut_only','ff_only','other','ff_per_register_site',
                     'tx_exclusive','tx_shared','outside_tx','tx_ff','used_below_25','used_below_39']],
        'paths': [['design','rows','setup_ns','from','to','total_ns','logic_ns','route_ns']],
        'resets': [['design','rows',*resets.FIELDS]],
    }
    baselines = {}
    for bottom in (0,25,39):
        for kind, original in [('reference', ref), ('reduced', reduced)]:
            run = work/f'floor{bottom}'/kind if bottom else original
            metrics = check_run(run, kind, bottom)
            if bottom:
                check_release(run, bottom, metrics)
            with (run/'sites.tsv').open() as stream:
                sites = {r['site'] for r in csv.DictReader(stream, delimiter='\t')}
            occupied = len(sites)
            rows = [int(s.split('Y')[1]) for s in sites]
            require(occupied == int(metrics['Slice']) and min(rows) >= bottom, (run, occupied))
            blocked = bottom*82
            available = TOTAL-blocked
            if not bottom:
                baselines[kind] = occupied
            groups = fill.measure(run)
            density = fill.distribution(run)[-1]
            links = packing.measure(run)
            tables['comparison'].append([kind, bottom, blocked, available, occupied, available-occupied,
                f'{100*occupied/TOTAL:.2f}', f'{100*occupied/available:.2f}',
                occupied-baselines['reference'], occupied-baselines[kind], occupied-TARGET,
                metrics['Slice LUTs'], metrics['Slice Registers'], metrics['Block RAM Tile'],
                metrics['DSPs'], groups[0], metrics['setup'], metrics['hold']])
            tables['packing'].append([kind, bottom, *groups[10:14], density, *links[:3], links[4],
                                      sum(y < 25 for y in rows), sum(y < 39 for y in rows)])
            tables['paths'].append([kind, bottom, *paths.limiting(run)[1:]])
            for row in resets.verify(run/'resets'):
                tables['resets'].append([kind, bottom, *(row[field] for field in resets.FIELDS)])
    for name, data in tables.items():
        with (dest/(name+'.csv')).open('w') as stream:
            csv.writer(stream, lineterminator='\n').writerows(data)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
