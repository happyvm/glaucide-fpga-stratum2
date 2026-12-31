#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Continuous mixed TX at 39.996, 40 and 40.004 ns per nibble. RX stays nominal."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

from mix import ALL, NONCE, PORT, Q, TB, X, ntp, replay, score, stimulus, udp, unicast

PLAN = [token for mode in ALL * 4 for token in ('e4', mode)]


def simulate(top, folder, period, phase):
    folder.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text()
    old = 'initial begin #8; forever #20 tx'
    assert tb.count(old) == 1
    (folder / 'tb.sv').write_text(tb.replace(old, f'initial begin #{phase}; forever #{period/2000:.3f} tx'))
    # Keep every observed clock edge at ps resolution, including events on
    # either side of a 100 MHz edge. The original passive monitor has no delays.
    watch = (X / 'watch.sv').read_text()
    assert watch.count('1ns/1ps') == 1
    (folder / 'watch.sv').write_text(watch.replace('1ns/1ps', '1ps/1ps'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', replay.LEAP, 'watch.sv'], cwd=folder, check=True, timeout=60)
    echoes = stimulus(folder / 'mii.hex', PLAN, 1452, 0)
    with (folder / 'run.log').open('w') as stream:
        subprocess.run(['vvp', 'sim', '+li=0', '+ticks=3000000'], cwd=folder, stdout=stream,
                       stderr=subprocess.STDOUT, check=True, timeout=150)
    return (folder / 'run.log').read_text().splitlines(), echoes


def pins(events, tx, phase, period):
    # Reuse the preamble, IFG, FCS and SFD checks in integer nibble units.
    base = phase*1000 + period//2
    rows = []
    for t, symbol in events['TX' if tx else 'RX']:
        cycle, residue = divmod(t-base, period)
        assert not residue and cycle >= 0
        rows.append((cycle*40, symbol))
    for sfd, end, frame in score._wire(rows, tx):
        yield base+(sfd//40)*period, base+(end//40)*period, frame


def inspect(lines, echoes, period, phase):
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    ev = score._events(lines)
    trace = [(int(c), int(n, 16)) for _, c, n in
             (line.split() for line in lines if line.startswith('TX '))]
    frames = iter(unicast(trace))
    tx, rx = list(pins(ev, True, phase, period)), list(pins(ev, False, 2, 40000))
    assert len(rx) == len(PLAN) == len(ev['DEC']) + len(echoes)
    assert len(tx) == len(PLAN)+1 and tx[0][2][0] & 1
    assert ev['FINAL'][0][1:] == (len(tx), len(tx), 0)
    for stage in 'COMMIT START LAST TAKE CAP OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == len(tx), stage
    words = list(score._packets(ev['WORD'], True))
    assert len(words) == len(tx)
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30000 - ((t-boot) % 10000)

    seen, since = set(), 0
    for j, (sfd, end, raw) in enumerate(tx):
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        take, = ev['TAKE'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        assert take == sfd+period and cap == third_sys(take)
        assert now == fast and stamp == now-258
        ok, win = ev['OK'][j]
        assert ok == ev['LAST'][j][0]+16*period and win == 15
        assert ev['RETIRE'][j] == (third_sys(ok), j, cookie, stamp)
        for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
            assert ev[stage][j][1] == (cookie << 64) | stamp
        if not j:
            continue
        family, ip = next(frames)
        assert (ip.dst, ip.src) == replay.HOSTS[family]
        proto = ip.proto if family == 4 else ip.next_header
        if proto == 17:
            assert ip.payload[6:8] != bytes(2)
            segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
            i = segment.dport-PORT
            assert segment.sport == 123 and 1 <= i <= len(PLAN)
            pkt = ntp.NtpPacket.parse(segment.payload)
            assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
            key = int(PLAN[i-1][0] == 's')
            assert PLAN[i-1] == ('s' if key else 'n') + str(family)
            assert pkt.extensions == replay.signature(segment.payload[:48], key)
            assert pkt.orig_ts == NONCE+i and pkt.recv_ts != 0
            assert cookie == (score._slot(int(family == 6), int.from_bytes(ip.dst, 'big'), key) << 64) | pkt.recv_ts
            assert abs((stamp-pkt.recv_ts)*1e9/Q - (sfd-rx[i-1][0])/1000) < 40
            err = round((pkt.xmit_ts-stamp)*1e9/Q, 3)
        else:
            assert proto == 1 and family == 4 and cookie == 0
            i = int.from_bytes(ip.payload[6:8], 'big')
            assert ip.payload == echoes[i]
            err = ''
        assert i not in seen
        seen.add(i)
        if j == 1 or sfd != tx[j-1][1]+(24+15)*period:
            since = sfd
        yield [period, phase, i, PLAN[i-1], j, (sfd-since)/1000, (sfd-rx[i-1][0])/1000, err]
    assert len(seen) == len(PLAN) and next(frames, None) is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phase', type=int, default=8, choices=range(40))
    parser.add_argument('--period', type=int, nargs='+', choices=(39996, 40000, 40004),
                        default=(40000, 39996, 40004))
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('period_ps phase_ns request token reply continuous_ns latency_ns t3_error_ns'.split())
    for period in args.period:
        folder = args.work.resolve() / f'{period}-{args.phase}'
        lines, echoes = simulate(args.rtl.resolve(), folder, period, args.phase)
        rows = list(inspect(lines, echoes, period, args.phase))
        writer.writerows(rows)
        sys.stdout.flush()
        err = [r[-1] for r in rows if r[-1] != '']
        print(period, 'ps', len(rows), 'replies, max continuous ns', max(r[5] for r in rows),
              'T3 error ns', min(err), max(err), 'above 100 ns', sum(abs(e)>100 for e in err),
              file=sys.stderr)


if __name__ == '__main__':
    main()
