#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Identify responses canceled only by the 4 us recovery interval."""
import csv
from pathlib import Path
import sys
import train


def outputs(root):
    for case in ('echo4', 'echo6', 'ntp'):
        for hold in (0, 10000, 40000, 75000, 100000):
            lines = (root/case/f'00-{hold}.log').read_text().splitlines()
            events = train.score._events(lines)
            resume = int(train.samples(lines, 'RESUME')[0][0])
            dropped = {slot for _, slot, _ in events['DROP']}
            for j, (commit, raw, _) in enumerate(train.score._packets(events['WORD'], True)):
                packet = train.score._ntp(raw)
                if packet is None:
                    continue
                request = packet.dport - train.PORT
                t3 = packet.times[2]
                profile = ('s' if packet.key else 'n') + ('6' if packet.v6 else '4')
                (freeze,) = [t for t, stamp, _, _ in events['T3'] if stamp == t3]
                error = round((t3-events['CAP'][j][-1])*1e9/train.Q, 3)
                yield (case, hold, request, profile, resume, freeze, commit, error, raw), j in dropped


if __name__ == '__main__':
    control, candidate = map(Path, sys.argv[1:])
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('case hold_ns request profile resume_ns freeze_ns commit_ns control_error_ns'.split())
    count = 0
    for (before, old), (after, new) in zip(outputs(control), outputs(candidate), strict=True):
        assert before == after and (not old or new)
        count += 1
        if new and not old:
            writer.writerow(before[:-1])
    assert count == 200
