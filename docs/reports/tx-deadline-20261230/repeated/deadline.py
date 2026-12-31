#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay v7 traffic and check v8 expiry against MII edges and emitted timestamps."""
import argparse
from bisect import bisect_right
import csv
from pathlib import Path
import sys
from zlib import crc32

from replay_cases import HERE, OLD, build_v8, repeated
from repeated import bench, launch, ndp, score

PLAN = repeated.PLAN
NTP = [i for i, t in enumerate(PLAN, 1) if t in bench.KEY]
REF = {}
for path in (OLD/'repeated/v7.csv', HERE/'v7-extra.csv'):
    with path.open() as stream:
        for record in csv.DictReader(stream):
            key = int(record['phase_ns']), record['case'], int(record['index'])
            assert key not in REF
            REF[key] = record


def timing(ev, case, boot):
    ids, steps, duration = repeated.CASES[case]
    pauses = ev['HOLD']
    assert [(j, step) for _, j, step in pauses] == [(j, step) for j in ids for step in steps]
    assert ev['RESUME'] == [(t+duration,) for t, _, _ in pauses]

    def tick(t):
        assert all(t < stop or t > stop+duration for stop, _, _ in pauses)
        return t - duration * sum(stop < t for stop, _, _ in pauses)

    def wall(t):
        return t + duration * sum(stop-k*duration < t for k, (stop, _, _) in enumerate(pauses))

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    # Reconstruct drift from raw TX rising edges. For a stall the old
    # counter saturates after seven absent samples (four above nominal).
    edges = [t for t, in ev['EDGE']]
    observed = [third_sys(t) for t in edges]
    lag = [0]
    for prev, current in zip(edges, edges[1:]):
        assert tick(current) - tick(prev) == 40
        lag.append(lag[-1] + min(4, (third_sys(current)-third_sys(prev))//10-4))

    def drift(first, cap):
        i = bisect_right(observed, first)-1
        j = bisect_right(observed, cap)-1
        assert 0 < i < j and observed[j] == cap
        return lag[j] - lag[i]

    # Reuse the store/MAC byte decoder with the clock stopped intervals
    # removed. All reported ns values retain the pauses.
    frames = repeated.mac_frames({'BYTE': [(tick(t), f, w) for t, f, w in ev['BYTE']]}, -1, 0)
    for k, (stop, j, position) in enumerate(pauses):
        assert stop-k*duration == frames[j][0]-15*40 + position*40 - 20
    pins = [(tick(t), val & 15) for t, val in ev['TX'] if val & 16]
    return frames, pins, tick, wall, third_sys, drift


def check(lines, case, phase, controls=None, *, absolute=False):
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    boot, = ev['BOOT'][0]
    frames, pins, tick, wall, third_sys, drift = timing(ev, case, boot)
    clocks = [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]
    words = list(score._packets(ev['WORD'], True))
    rx = list(score._wire(ev['RX'], False))
    n = len(PLAN)+1
    assert len(rx) == n-1 and len(clocks) == len(words) == len(frames) == n
    assert ev['FINAL'][0][1:] == (n, n, 0) and not ev['CANCEL']
    dropped = {slot for _, slot, _ in ev['DROP']}
    assert len(dropped) == len(ev['DROP']) == len(ev['BAD']) == len(ev['EXPIRE'])
    assert dropped.issubset(NTP) and not dropped.intersection((21, 22))
    for stage in 'COMMIT START LAST TAKE CAP GRANT FCS QUARANTINE OPEN DELTA'.split():
        assert len(ev[stage]) == n, stage
    for stage in 'OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == n-len(dropped), stage
    assert len(ev['META']) == len(ev['ROUTE']) == len(ev['T3']) == len(NTP)
    assert len(ev['NA_QUEUE']) == len(ev['NA_GRANT']) == PLAN.count('ns')
    if case.startswith('arp'):
        assert PLAN[2:4] == ['a', 'n6'] and ev['COMMIT'][4][0] < ev['HOLD'][0][0]
    expected, rows = [], []
    passed = failed = offset = 0
    retired = sorted(ev['DROP'] + ev['RETIRE'])
    assert [r[1] for r in retired] == list(range(n))
    for j, (start_d, end, raw) in enumerate(frames):
        sfd = wall(start_d)
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        assert crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little')
        token = PLAN[j-1] if j else 'boot'
        if token == 'ns':
            family, i, pkt = ndp.identify(raw, cookie)
        else:
            family, i, pkt = bench.identify(raw, cookie, PLAN)
        grant, winner, reserved = ev['GRANT'][j]
        fcs, = ev['FCS'][j]
        assert i == j and family == winner and grant < fcs < commit
        assert family or not reserved
        cap, now, fast, stamp = ev['CAP'][j]
        assert ev['TAKE'][j][0] == clocks[j][0] == sfd and cap == third_sys(sfd)
        # At the SYS edge preceding capture, the current slot already
        # existed and no earlier cookie was still being retired.
        assert commit < cap - 10 and (not j or retired[j-1][0] < cap - 10)
        assert now == fast and stamp == now-86 and abs(stamp-clocks[j][1]) <= 1

        # The previous frame's delay must not be inherited. Independently
        # locate the first accepted word of each packet and its TX edge.
        opening, anchor = ev['OPEN'][j]
        assert opening == ev['WORD'][offset][0] < commit
        offset += (len(raw)+3)//4
        at, head, delta, late, pending, reject = ev['DELTA'][j]
        measured = drift(opening, cap)
        assert head == anchor and at == cap and delta == measured % (1 << 18)
        assert late == (measured >= 9), (phase, case, j, delta)
        c, quarantine = ev['QUARANTINE'][j]
        assert c == commit
        assert pending == bool(quarantine or any(commit < t < sfd for t, in ev['GAP']))
        outside = late
        if absolute and pkt:
            # Independent, full-width comparison of the corrected stamp
            # against the decoded classic NTP response in this simulation.
            outside = abs(stamp - pkt.xmit_ts) > 429
        assert reject == bool(pkt and (pending or outside)) == (j in dropped)

        first = start_d - 15*40
        symbols = [x for octet in score.PREAMBLE + raw for x in (octet & 15, octet >> 4)]
        visible = [(t, x) for t, x in pins if first <= t < end]
        assert visible == [(first+40*k, x) for k, x in enumerate(symbols[:len(visible)])]
        expected.extend(visible)
        expire = confirmed = None
        if reject:
            expire, = ev['EXPIRE'][failed]
            result, = ev['BAD'][failed]
            assert commit < expire <= cap < result and len(visible) <= 18
            if not pending:
                assert expire == cap
            assert ev['DROP'][failed] == (third_sys(result), j, cookie)
            failed += 1
        else:
            assert len(visible) == len(symbols)
            result, win = ev['OK'][passed]
            assert win == 15
            assert ev['RETIRE'][passed] == (third_sys(result), j, cookie, stamp)
            for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
                assert ev[stage][passed][1] == (cookie << 64) | stamp
            confirmed = ev['NET'][passed][0]
            assert confirmed > result
            passed += 1
        assert tick(result) == tick(ev['LAST'][j][0])+16*40
        if not i:
            continue
        r = REF[phase, case, i] if controls is None else controls[i-1]
        assert r['token'] == token
        source = rx[i-1][0]
        assert source < grant
        for key, value in [('source_ns', source), ('grant_ns', grant), ('fcs_ns', fcs),
                           ('commit_ns', commit), ('internal_sfd_ns', sfd)]:
            assert int(r[key]) == value, (case, i, key, value, r[key])
        if token == 'ns':
            k = PLAN[:i-1].count('ns')
            admission, held = ev['NA_GRANT'][k]
            assert source < ev['NA_QUEUE'][k][0] < admission < grant and not held
        if not pkt:
            continue
        k = NTP.index(i)
        t3_out, t3, _, usage = ev['T3'][k]
        assert int(r['admit_ns']) == ev['ROUTE'][k][0] and int(r['t3_out_ns']) == t3_out
        assert pkt.xmit_ts == t3 and usage == 0
        acc = clocks[j][1]
        assert abs((acc-pkt.recv_ts)*1e9/bench.Q - (sfd-source)) < 40
        error = round((t3-acc)*1e9/bench.Q, 3)
        if r['status'] == 'ok':
            assert error == float(r['t3_pin_ns'])
        else:
            assert reject and pending
        # For this finite matrix the limit on unnecessary drops is zero,
        # including the accurate 4 x 20 ns and separated delay controls.
        if controls is None:
            assert bool(reject) == (abs(error) > 100), (phase, case, i, error, measured, reject)
        if case in ('control', 'short20', 'separate', 'last_only') or i > 20:
            assert not reject
        if i > 20:
            assert abs(error) < 50
        rows.append(dict(phase_ns=phase, case=case, index=i, token=token, t3_out_ns=t3_out,
                         first_word_ns=opening, commit_ns=commit, internal_sfd_ns=sfd,
                         drift_cycles=measured, pending=pending, expire_ns=expire,
                         visible_nibbles=len(visible), v7=r['status'], v8='drop' if reject else 'ok',
                         confirmed_ns=confirmed, internal_error_ns=error, t3_pin_ns=None if reject else error))
    assert offset == len(ev['WORD']) and expected == pins
    assert len(rows) == len(NTP) and passed + failed == n and failed == len(dropped)
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phases', type=int, nargs='+', choices=(8, 21), default=(8, 21))
    parser.add_argument('--cases', choices=list(repeated.CASES), nargs='+', default=list(repeated.CASES))
    args = parser.parse_args()
    writer = None
    for phase in args.phases:
        folder = args.work.resolve()/str(phase)
        build_v8(args.rtl.resolve(), folder, phase)
        for case in args.cases:
            rows = check(repeated.simulate(folder, case), case, phase)
            if writer is None:
                writer = csv.DictWriter(sys.stdout, list(rows[0]), lineterminator='\n')
                writer.writeheader()
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
