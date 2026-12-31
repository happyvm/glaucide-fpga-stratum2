#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay MII timing with a single SYS sample of relative capture uncertainty."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'tx-accuracy-20261230/repeated'))
import accuracy
from deadline import NTP, launch, score, timing

CASES = ('edge80', 'edge90')
PHASES = (8, 21)


def build(top, work, phase, mode):
    folder = work/f'{phase}-{mode}'
    folder.mkdir(parents=True)
    # Simulation copies only. The first synchronizer can see the previous
    # value at the transition. Leave the second stage and all consumers intact.
    rtl = top.read_text()
    if mode:
        marker = "  reg t_sfd = 1'h0;"
        rtl = accuracy.bench.replace_one(rtl, marker, marker+"""
  reg sampled_sfd = 0;
  always @(posedge clk) sampled_sfd <= rst ? 0 : t_sfd;""")
    if mode & 1:
        rtl = accuracy.bench.replace_one(rtl, 'phase1 <= phase;',
              'phase1 <= (sampled_sfd != t_sfd) ? phase1 : phase;')
    if mode & 2:
        rtl = accuracy.bench.replace_one(rtl, 'sf1 <= t_sfd;', 'sf1 <= sampled_sfd;')
    copy = folder/'top.v'
    copy.write_text(rtl)
    accuracy.build(copy, folder, phase)
    return folder


def run(top, work, phase, mode):
    folder = build(top, work, phase, mode)
    for case in CASES:
        accuracy.bench.simulate(folder, case)


def decode(log, case, mode):
    lines = log.read_text().splitlines()
    events = score._events(lines)
    accuracy.targets(events)
    frames, pins, _, wall, third, _ = timing(events, case, events['BOOT'][0][0])
    clocks = [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]
    assert len(frames) == len(clocks) == 23
    assert events['FINAL'][0][1:] == (23, 23, 0)
    dropped = {slot for _, slot, _ in events['DROP']}
    assert len(dropped) == len(events['DROP']) == len(events['EXPIRE'])
    assert dropped.issubset(NTP) and not dropped.intersection((21, 22))
    assert len(events['ACK']) == len(events['RETIRE']) == 23-len(dropped)
    assert sorted(row[1] for row in events['DROP'] + events['RETIRE']) == list(range(23))
    records = []
    observed = []
    for j, (start, end, raw) in enumerate(frames):
        sfd, acc = clocks[j]
        assert sfd == wall(start) == events['TAKE'][j][0]
        cap, now, fast, stamp = events['CAP'][j]
        assert cap == third(sfd) + (10 if mode & 2 else 0)
        assert events['DELTA'][j][-1] == (j in dropped)
        symbols = [x for octet in score.PREAMBLE + raw for x in (octet & 15, octet >> 4)]
        first = start - 15*40
        visible = [(t, x) for t, x in pins if first <= t < end]
        assert visible == [(first+40*k, x) for k, x in enumerate(symbols[:len(visible)])]
        assert (len(visible) < len(symbols)) == (j in dropped)
        observed.extend(visible)
        if j in NTP:
            t3 = events['TAG'][j][2]
            records.append((j, sfd, t3, acc, stamp, len(visible), int(j in dropped)))
    assert pins == observed
    return records


def report(work):
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('phase_ns case phase_delay sfd_delay slot sfd_ns t3_minus_pin_ntp stamp_minus_pin_ntp nibbles expired'.split())
    for phase in PHASES:
        for case in CASES:
            groups = [decode(work/f'{phase}-{mode}'/f'{case}.log', case, mode)
                      for mode in range(4)]
            # With classic timestamps the phase alone must not change the result.
            assert groups[0] == groups[1] and groups[2] == groups[3]
            for mode, records in enumerate(groups):
                for row, control in zip(records, groups[0], strict=True):
                    j, sfd, t3, acc, stamp, size, expired = row
                    assert row[:4] == control[:4]
                    if mode & 2:
                        assert stamp - control[4] in (42, 43)
                    out.writerow((phase, case, mode & 1, mode >> 1, j, sfd,
                                  t3-acc, stamp-acc, size, expired))


def main(top, work):
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(run, top, work, phase, mode)
                for phase in PHASES for mode in range(4)]
        for job in jobs:
            job.result()
    report(work)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    main(*[Path(a).resolve() for a in sys.argv[1:]])
