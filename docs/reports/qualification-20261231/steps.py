#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the signed MII history oracle with additional SYS/TX phases and step sizes."""
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tx-accuracy-20261230/jump'))
import probe


def main(top, work):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(('phase_ns step_ticks window step_after_sfd_ns cap_after_sfd_ns epoch_after_sfd_ns '
                     't3_pin_ns capture_pin_ns reject recorded next_xleave next_t3_reference_ns '
                     'li stratum').split())
    jobs = [(top, work, m, phase) for m in (probe.Q >> 10, 2 * probe.Q)
            for phase in (2, 12, 24, 34)]
    with ProcessPoolExecutor(max_workers=4) as pool:
        for rows in pool.map(run, jobs):
            writer.writerows(rows)
            sys.stdout.flush()


def run(job):
    top, work, magnitude, phase = job
    rows = []
    injection = probe.old.INJECT
    for sign in (-1, 1):
        # Input in 32.64, observed timestamps in 32.32.
        source = f"{(sign << 64) % (1 << 96):024x}"
        target = f"{(sign * magnitude << 32) % (1 << 96):024x}"
        injection = probe.positions.replace_one(injection, source, target)
    folder = work / str(magnitude) / str(phase)
    reference = probe.prepare(top, folder, phase, injection)
    ref = probe.score._events(reference)
    cap = ref['CAP'][1][0]
    rows.append([phase, 0, *probe.inspect(reference, reference, None, 0, idle_limit_ns=100)])
    for at in [ref['COMMIT'][1][0]+10, *range(cap-30, cap+11, 10)]:
        for sign in (-1, 1):
            lines = probe.old.shifted(folder, at, sign)
            row = probe.inspect(lines, reference, at, sign, magnitude, idle_limit_ns=100)
            rows.append([phase, sign*magnitude, *row])
    # The transmitter rounds launch to a 40 ns TX edge. A phase wrap
    # changes the idle offset, so lock each reference at tick precision.
    ticks = {2: 65, 12: 22, 24: -21, 34: 108}[phase]
    assert rows[0][6] == probe.old.ns(ticks)
    for row in rows[1:]:
        assert row[11] == probe.old.ns(ticks), row
    return rows


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(*[Path(arg).resolve() for arg in sys.argv[1:]])
