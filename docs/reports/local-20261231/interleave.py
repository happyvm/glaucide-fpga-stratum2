#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the actual interleaved reply when the two captures straddle SYS."""
import csv
from pathlib import Path
import sys
from concurrent.futures import ProcessPoolExecutor
from edges import accuracy, build, score, timing, PHASES

bench = accuracy.bench
ndp = bench.ndp
NONCE = 0x1122334455000002


def stimulus(folder, cookie):
    src, dst = ndp.replay.HOSTS[6]
    with (folder/'mii.hex').open('w') as stream:
        for i in (1, 2, 3):
            stream.write('00\n' * (1500 if i == 1 else 650))
            if i != 2:
                bench.bench.send(stream, *ndp.request(i, 'n6'))
                continue
            body = ndp.ntp.NtpPacket(poll=6, precision=-24, xmit_ts=ndp.NONCE+i,
                                    orig_ts=cookie, recv_ts=NONCE).build()
            data = ndp.udp.UdpDatagram(ndp.PORT+i, 123, body).build(src, dst)
            ip = ndp.ipv6.IPv6Packet(src, dst, 17, data).build()
            bench.bench.send(stream, ndp.eth.ETHERTYPE_IPV6, ip, ndp.BOARD)


def run(top, work, phase, mode):
    folder = build(top, work, phase, mode)
    # Wait for history initialization, then learn the first T2 from a
    # deterministic control and require the actual run to reproduce it.
    stimulus(folder, 0)
    initial = score._events(bench.simulate(folder, 'control'))
    words = list(score._packets(initial['WORD'], True))
    cookie = score._ntp(words[1][1]).times[1]
    stimulus(folder, cookie)
    rows = []
    for slip in range(8, 13):
        case = f'plus{slip}'
        bench.CASES[case] = ([2], list(range(1,slip+1)), 10)
        lines = bench.simulate(folder, case)
        ev = score._events(lines)
        frames, pins, _, wall, third, _ = timing(ev, case, ev['BOOT'][0][0])
        assert len(frames) == len(ev['CAP']) == 4 and ev['FINAL'][0][1:] == (4,4,0)
        first = score._ntp(frames[1][2])
        reply = score._ntp(frames[2][2])
        third_reply = score._ntp(frames[3][2])
        assert first.times[1] == cookie and reply.times[0] == NONCE
        assert reply.times[2] == ev['CAP'][1][-1] and ev['TAG'][2][1] == 0
        assert third_reply.times[0] == ndp.NONCE+3 and ev['TAG'][3][1] == 1
        start, end, raw = frames[2]
        pin = wall(start)
        cap, head, delta, late, pending, reject = ev['DELTA'][2]
        assert ev['TAKE'][2][0] == pin and cap == third(pin) + (10 if mode & 2 else 0)
        assert not pending and not ev['GAP']
        assert delta == slip + (mode >> 1) - (4 if mode == 2 else 0)
        assert reject == late == (delta >= 9)
        assert [j for _,j,_ in ev['DROP']] == ([2] if reject else [])
        assert [r[1] for r in ev['RETIRE']] == ([0,1,3] if reject else [0,1,2,3])
        assert len(ev['ACK']) == 4-reject
        first_tick = start - 15*40
        visible = [(t, x) for t, x in pins if first_tick <= t < end]
        count = len(visible)
        symbols = [x for octet in score.PREAMBLE + raw for x in (octet & 15, octet >> 4)]
        assert count == (18 if reject else len(symbols))
        assert visible == [(first_tick+40*k, x) for k, x in enumerate(symbols[:count])]
        rows.append((phase, mode & 1, mode >> 1, slip, delta, pin, count, reject))
    return rows


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('assertions required')
    top, work = [Path(a).resolve() for a in sys.argv[1:]]
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('phase_ns phase_delay sfd_delay slip_sys drift_sys sfd_ns nibbles expired'.split())
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(run, top, work, phase, mode)
                for phase in PHASES for mode in range(4)]
        for job in jobs:
            out.writerows(job.result())
