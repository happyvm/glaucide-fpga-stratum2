#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the exact bounded reservation and the actual poll-to-FCS time."""
import csv
from pathlib import Path
import sys


def one(rows_path, work, family):
    with rows_path.open() as stream:
        cases = list(csv.DictReader(stream))
    assert len(cases) == 30
    holds = []
    cycles = []
    prior = []
    for row in cases:
        mode = row['mode']
        log = work / f"{mode}-{row['case']}-{row['echo']}.log"
        trace = {}
        for line in log.read_text().splitlines():
            if line.startswith('COL '):
                _, event, *values = line.split()
                trace.setdefault(event, []).append(values)
        (grant, reserved), = trace['POLL']
        (meta,), = trace['META']
        (release, held), = trace['RELEASE']
        grant, meta, release, held = map(int, (grant, meta, release, held))
        assert not int(reserved) and (meta - grant) % 20 == 0
        assert (meta == grant) == (row['case'] == 'edge')
        ahead = max(0, 192 - (meta - grant)//20) if grant <= meta else 0
        setup = 160 if mode[0] == 's' else 24
        assert held == setup + ahead and release == meta + 20*(held + 1)
        assert grant <= meta or grant >= release
        index = 1 + int(row['echo']) + int(int(row['poll_commit_minus_server_ns']) > 0)
        final, size = map(int, trace['BODY'][index])
        assert size == (110 if family == 4 else 130) and (final - grant) % 20 == 0
        cycles.append((final - grant)//20)
        if grant <= meta:
            prior.append(cycles[-1])
        if family == 6 and row['case'] in ('overtake', 'late') and mode == 's6':
            busy = row['case'] == 'overtake'
            assert trace['BUSY'] == [[str(grant),str(int(busy))]]
            take, = [int(t) for t, port in trace['UDP6'] if port == '123']
            assert take - grant == (300 if busy else 20)
            if busy:
                assert int(trace['LAST6'][0][0]) == grant + 280
        holds.append(held)
    assert len(prior) == 20 and 0 < min(prior) <= max(prior) <= 192
    assert min(holds) == 24 and max(holds) == 352
    t3 = [float(row['t3_error_ns']) for row in cases]
    t1 = [float(row['t1_pin_ns']) for row in cases]
    assert max(map(abs, t3)) <= 100
    return (family, len(cases), min(cycles), max(cycles), sum(v > 192 for v in cycles),
            len(prior), max(prior), 192-max(prior),
            min(holds), max(holds), min(t3), max(t3), min(t1), max(t1))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('enable Python assertions')
    if len(sys.argv) != 5:
        raise SystemExit('measure.py WORK4 CSV4 WORK6 CSV6')
    w4, c4, w6, c6 = map(Path, sys.argv[1:])
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('upstream cases min_fcs_cycles max_fcs_cycles above_192 prior_cases max_prior_fcs_cycles prior_slack_cycles min_hold_cycles max_hold_cycles min_t3_error_ns max_t3_error_ns min_t1_pin_ns max_t1_pin_ns'.split())
    writer.writerow(one(c4, w4, 4))
    writer.writerow(one(c6, w6, 6))
