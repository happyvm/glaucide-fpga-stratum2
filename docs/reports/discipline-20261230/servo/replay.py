#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Sweep external generation changes on the tagged servo of a generated split top."""
import argparse
from collections import Counter, namedtuple
import csv
from pathlib import Path
import re
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
MODULE = 'arty_top_core_sync_engine_servo'
Q, SMALL, CQ, MAXTRIM = 1 << 32, 1 << 19, 720575940, 92233720
KIND = ('NSET', 'FREQ', 'SYNC', 'SPIK-return', 'PANIC-return', 'SPIK-slew')
MODE = ('nominal', 'advance', 'retreat', 'skip4', 'exhaustion', 'notice-plus', 'notice-minus')
Obs = namedtuple('Obs', '''
    k poll mode front phase original learned freq tr trim trim_errors state lock corrected
    freq_errors lock_errors first_lock next_freq next_trim next_state next_lock
''')


def expected_phase(front, p):
    if front in (0, 51+p):
        return 0
    if front == 1:
        return 6
    if front < 32:
        return 1
    if front < 32+p:
        return 2
    if front < 49+p:
        return 3
    return 4 if front == 49+p else 5


def sweep(notices):
    for k in range(len(KIND)):
        for p in (range(4, 11) if k == 1 else [4, 6, 10]):
            yield k, p, 0, 0
            for m in range(1, 7 if notices else 5):
                for i in range(1, 51 + p + (m > 4)):
                    yield k, p, m, i


def validate(o, baseline):
    # Independent integer oracle for this bench. Every uncontested processing
    # event after training is at least one poll after the prior correction.
    k, p, m = o.k, o.poll, o.mode
    n = (0, 2, 5, 2, 2, 2)[k]
    rate = (SMALL * CQ) >> (24+p)
    learned = max(0, n-1) * (rate >> 1)
    elapsed = (n << p) + (901 if k == 5 else (1 << p) if k >= 3 else 0)
    seconds = (65536 + elapsed) * Q
    sign = -1 if k in (1, 3) else 1
    magnitude = Q if k == 5 else 1 << 21
    c = (magnitude * CQ) >> (24+p)
    # First acquisition and large persistent phase error do not integrate.
    integral = 0 if k in (0, 5) else c >> (1 if k == 1 else 3)
    nominal_f = learned + sign * integral
    nominal_tr = min(MAXTRIM, nominal_f + sign * (c >> 1))
    nominal_state = (3, 3, 4, 4, 4, 2)[k]

    def check(field, wanted):
        actual = getattr(o, field)
        if actual != wanted:
            raise ValueError(f'{field}: expected {wanted}, got {actual}, {o}')

    check('phase', expected_phase(o.front, p))
    check('original', (0, 3, 4, 2, 5, 2)[k])
    check('learned', learned)
    if not m or baseline:
        check('freq', nominal_f)
        check('tr', nominal_tr)
        check('trim', nominal_f if m == 2 else nominal_tr)
        check('state', nominal_state)
        check('lock', int(m != 2 and k != 5))
        check('corrected', seconds)
    else:
        for field in ('freq_errors', 'trim_errors', 'lock_errors', 'lock'):
            check(field, 0)
        check('freq', learned)
        check('trim', learned)
        # When the clock has advanced, both outputs must agree with the
        # retained integrator. A backstep may hide tr via the age mux.
        check('tr', learned)

    if m == 4:
        check('next_lock', o.lock)
        check('next_freq', o.freq)
        check('next_trim', o.trim)
    elif m and not baseline:
        # The first valid observation after a generation change must start
        # a new integral interval without accumulating stale elapsed time.
        check('next_lock', 1)
        check('next_freq', learned)
        check('next_trim', learned - (rate >> 1))
    elif not m:
        nominal_next = nominal_f - (rate >> (1 if k in (0, 1) else 3))
        check('next_freq', nominal_next)
        check('next_trim', nominal_next - (rate >> 1))
        check('next_state', 3 if k in (0, 1) else 4)
        check('next_lock', 1)


def simulate(top, baseline):
    source = top.read_text()
    rtl, = re.findall(rf'^module {MODULE}\(.*?^endmodule', source, re.M | re.S)
    if ('leaps_data' in rtl) == baseline:
        raise ValueError('Expected old interface only with --baseline')
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / 'dut.v').write_text(rtl)
        options = [] if baseline else ['-DLEAPS']
        subprocess.run(['iverilog', '-g2012', *options, '-s', 'bench', '-o', 'sim',
                        'dut.v', str(HERE / 'bench.sv')], cwd=work, check=True)
        proc = subprocess.run(['vvp', 'sim'], cwd=work, stdout=subprocess.PIPE,
                              text=True, timeout=100)
        if proc.returncode:
            raise RuntimeError(proc.stdout[-1000:])
        return proc.stdout.splitlines()


def run():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('top', type=Path)
    ap.add_argument('--baseline', action='store_true', help='check the uncorrected RTL')
    ap.add_argument('--raw', type=Path, help='optional CSV with all observations')
    args = ap.parse_args()
    lines = simulate(args.top, args.baseline)
    steps = ['STEP -1 1', 'STEP 1 1', 'STEP -1 4', 'STEP 1 4']
    if lines[:4] != steps:
        raise ValueError('missing acquisition controls')
    idle = [] if args.baseline else [
        'FREQ -1 0', 'FREQ 1 0', 'FREQ -1 1', 'FREQ 1 1', 'SPIK 900',
        *(f'IDLE {k} {i}' for k in range(2) for i in range(1, 11)),
    ]
    if lines[4:4+len(idle)] != idle:
        raise ValueError('missing idle controls')
    rows = []
    summary = Counter()
    for line, case in zip(lines[4+len(idle):], sweep(not args.baseline), strict=True):
        tag, *fields = line.split()
        o = Obs(*map(int, fields))
        if tag != 'OBS' or o[:4] != case:
            raise ValueError((line, case))
        rows.append(o)
        validate(o, args.baseline)
        if o.mode:
            summary['any'] += 1
            summary['changed'] += o.freq != o.learned
            summary['slew'] += o.tr != o.learned
            summary['visible'] += o.trim != o.learned
    if args.baseline and tuple(summary[k] for k in ('any', 'changed', 'slew', 'visible')) != (
            4996, 3636, 4996, 4656):
        raise ValueError(f'baseline mismatch {summary}')
    if args.raw:
        with args.raw.open('w') as f:
            writer = csv.writer(f, lineterminator='\n')
            writer.writerow(Obs._fields)
            writer.writerows(rows)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['entry', 'stimulus', 'cases', 'freq_changed', 'tr_changed',
                     'trim_changed', 'locked', 'new_corrections'])
    for k in range(len(KIND)):
        for m in range(5 if args.baseline else 7):
            cases = [o for o in rows if (o.k, o.mode) == (k, m)]
            writer.writerow([KIND[k], MODE[m], len(cases),
                             sum(o.freq != o.learned for o in cases),
                             sum(o.tr != o.learned for o in cases),
                             sum(o.trim != o.learned for o in cases),
                             sum(o.lock for o in cases), len(cases) if m != 4 else 0])
    print(f'{len(steps)} acquisition controls, {len(idle)} idle controls and {len(rows)} servo cases passed',
          file=sys.stderr)


if __name__ == '__main__':
    run()
