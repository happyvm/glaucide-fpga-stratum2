#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pauses entirely before the first SYS write, while another frame is on TX."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "repeated"))
from replay_cases import build_v8, repeated as bench

# Target, prior MII frame, low phases to extend, additional ns per phase.
CASES = {
    'v4_signed': (8, 7, list(range(36, 68, 4)), 20),
    'v4_plain': (11, 9, [155, 156, 157], 40),
    'v6_plain': (4, 2, [195, 196, 197], 40),
}


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled")
    top, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    bench.CLOCK = bench.replace_one(bench.CLOCK, "reg [63:0] steps;", "reg [255:0] steps;")
    bench.CLOCK = bench.replace_one(bench.CLOCK, "pos < 64", "pos < 256")
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns case target prior t3_out_ns first_pause_ns last_resume_ns open_ns delta_cycles sfd_ns error_ns'.split())
    for phase in (8, 21):
        folder = work / str(phase)
        build_v8(top, folder, phase)
        for case, (target, prior, positions, pause) in CASES.items():
            bench.CASES[case] = ([prior], positions, pause)
            lines = bench.simulate(folder, case)
            ev = bench.score._events(lines)
            rows = list(bench.inspect(lines, case, phase))
            row = rows[target-1]
            assert row['index'] == target and row['status'] == 'ok'
            assert len(rows) == 22 and not ev['GAP'] and not ev['DROP']
            opened, baseline = ev['OPEN'][target]
            _, head, delta, late, pending, reject = ev['DELTA'][target]
            assert head == baseline and not (late or pending or reject)
            begin, end = ev['HOLD'][0][0], ev['RESUME'][-1][0]
            assert row['t3_out_ns'] < begin < end < opened
            assert abs(row["t3_pin_ns"]) > 100
            writer.writerow([phase, case, target, prior, row['t3_out_ns'], begin, end, opened,
                             delta, row['internal_sfd_ns'], row['t3_pin_ns']])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
