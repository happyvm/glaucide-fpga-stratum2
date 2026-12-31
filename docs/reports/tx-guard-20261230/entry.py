#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Sweep the opening edge of the month-end guard on split MII."""
import argparse
import csv
from pathlib import Path
import sys

from replay_guard import bench, build, events, rows, simulate


def trials(full):
    for ip, signed, t3, last in [(4, 0, 60695, 60715), (4, 1, 64715, 67235),
                                 (6, 0, 62315, 62335), (6, 1, 66335, 68855)]:
        for li in (0, 1, 2):
            yield ip, signed, li, 'blocked', t3 - 1200
            # The spacing of status snapshots selects different
            # handshakes for the same preload relative to T3.
            at_meta = not full and (ip, signed) in ((4, 1), (6, 0))
            edge = 'meta' if at_meta else 'body'
            if full and (ip, signed) == (6, 1):
                edge = 'sign'
            yield ip, signed, li, edge, t3 - 110
            if (ip, signed) == (6, 0):
                yield ip, signed, li, 'early_drain' if full else 'last', t3 + 80
            if signed:
                yield ip, signed, li, 'trailer', last - 1100
            yield ip, signed, li, 'drain', last + 500
            yield ip, signed, li, 'outside', last + 12000


def check(work, ip, signed, li, name, when):
    ticks = 1_562_500 + (when - 1000) // 10
    lines, stats, req = simulate(work, ip, signed, li, name, ticks)
    (start, high), = rows(lines, 'GUARD ')
    (slow,), = rows(lines, 'CLOSING ')
    start = int(start)
    assert high == '1' and not events(lines, 'step')
    assert 0 < start - int(slow) < 1000
    (decision,) = events(lines, 'done,')
    assert bool(events(lines, 'meta')) == (name not in ('blocked', 'meta'))
    commits = events(lines, 'commit_ntp')
    replies = list(bench.sent(lines))
    assert len(commits) == len(replies) == stats['server'] == stats['saves'] == len(rows(lines, 'RECORD '))
    assert len(events(lines, 'abort')) == stats['rewinds'] == int(name in ('body', 'trailer', 'last', 'sign'))
    assert len(commits) == int(name in ('drain', 'early_drain', 'outside'))
    t3 = last = commit = sfd = ''
    if name == 'meta':
        assert start == int(decision) + 20 and not rows(lines, 'LAST ')
    elif name == 'blocked':
        assert start < int(decision) and not rows(lines, 'LAST ')
    else:
        (t3,) = map(int, events(lines, 't3'))
        (end, error), = rows(lines, 'LAST ')
        last = int(end)
        assert int(error) == stats['rewinds']
        if name == 'body':
            assert int(decision) < start <= t3, (name, decision, start, t3)
        if name == 'last':
            assert start == last
        if name in ('sign', 'trailer'):
            assert t3 < start <= last
    if replies:
        (sfd, _, packet), = replies
        commit = int(commits[0])
        assert t3 < last < commit < sfd
        assert last < start < commit if name != 'outside' else sfd < start
        src, dst, port, key, tx, _, _ = req
        assert (packet.v6, packet.src, packet.dst, packet.dport) == (
            int(ip == 6), int.from_bytes(dst, 'big'), int.from_bytes(src, 'big'), port)
        assert packet.times[0] == tx and packet.body[1] == 2 and packet.body[0] >> 6 == li
        assert packet.body[48:] == bench.replay.signature(packet.body[:48], key)
        actual, = [int(a, 16) >> 32 for t, a, _ in rows(lines, 'SFD ') if int(t) == sfd]
        assert abs(bench.delta(packet.times[2], actual)) <= 23
    return [ip, signed, li, name, ticks, slow, start, decision, t3, last, stats['rewinds'], commit, sfd]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--full', action='store_true', help='expect uncompressed metadata channels')
    args = parser.parse_args()
    folder = args.work.resolve()
    build(folder, args.rtl.resolve())
    output = csv.writer(sys.stdout, lineterminator='\n')
    output.writerow('ip signed li scenario preload slow_ns guard_ns decision_ns t3_ns last_ns rewinds commit_ns sfd_ns'.split())
    for item in trials(args.full):
        output.writerow(check(folder, *item))
        sys.stdout.flush()
