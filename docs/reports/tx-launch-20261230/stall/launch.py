#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check SFD launch and signed interleaved history across a stopped TX clock."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'tx-latency-20261230/stall'
sys.path.insert(0, str(OLD))
import stall
from mix import NONCE, PORT, Q, TB, X, ntp, replay, score, udp, unicast


def build(top, folder, phase):
    folder.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text()
    old = '  initial begin #8; forever #20 tx = !tx; end'
    assert tb.count(old) == stall.CLOCK.count('#8;') == 1
    clock = stall.CLOCK.replace('#8;', f'#{phase};')
    # Use the registered marker to identify the
    # actual D nibble at the pins. Keep the same stop trigger as the control.
    for name, template in [('tb.sv', tb.replace(old, clock)), ('watch.sv', (X / 'watch.sv').read_text()),
                           ('leap.sv', replay.LEAP.read_text())]:
        (folder / name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)


def samples(lines, kind):
    return [line.split()[1:] for line in lines if line.startswith(kind+' ')]


def transport(ev, pins, stop, hold):
    """Check all commits and captures, including the boot ARP and ICMP."""
    def tick(t):
        assert t < stop or t > stop+hold, ('TX edge while stopped', t)
        return t-hold if t > stop else t

    def wall(t):
        return t+hold if t > stop else t

    # Collapse the pause only while checking MII nibble cadence, FCS and IFG.
    # Convert the SFD and end back to physical simulation time immediately.
    symbols = [(tick(t), value) for t, value in ev['TX']]
    wire = [(wall(t), wall(end), raw) for t, end, raw in score._wire(symbols, True)]
    n = len(wire)
    assert wire[0][2][0] & 1 and len(pins) == n
    assert ev['FINAL'][0][1:] == (n, n, 0)
    for stage in 'COMMIT START LAST TAKE CAP OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == n, stage
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    words = list(score._packets(ev['WORD'], True))
    assert len(words) == n
    for j, (sfd, end, raw) in enumerate(wire):
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        take, = ev['TAKE'][j]
        cap, now, fast, stamp = ev['CAP'][j]
        launch, acc = pins[j]
        assert take == launch == sfd, ('launch', j, take, launch, sfd)
        assert cap == third_sys(sfd), ('capture', j, cap, sfd)
        assert now == fast and stamp == now-86, ('bias', j, now-stamp)
        assert abs(stamp-acc) <= 1, ('pin', j, stamp-acc)
        ok, win = ev['OK'][j]
        assert tick(ok) == tick(ev['LAST'][j][0])+16*40 and win == 15
        assert ev['RETIRE'][j] == (third_sys(ok), j, cookie, stamp)
        for stage in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
            assert ev[stage][j][1] == (cookie << 64) | stamp
    return wire


def inspect(lines, plan, echoes, case, hold):
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    (marker,) = samples(lines, 'HOLD')
    stop, enabled, strobe = map(int, marker)
    assert samples(lines, 'RESUME') == [[str(stop+hold)]]
    assert (enabled, strobe) == (int(case != 'idle'), int(case in ('capture', 'history')))
    pins = [(int(t), int(acc, 16)) for t, acc in samples(lines, 'PIN')]
    tx = transport(ev, pins, stop, hold)
    rx = list(score._wire(ev['RX'], False))
    frames = list(unicast((int(t), int(v, 16)) for t, v in samples(lines, 'TX')))
    assert len(rx) == len(plan) == len(frames) == len(tx)-1
    assert len(ev['T3']) == len(ev['DEC']) == 2 and not ev['CANCEL']
    first = len(plan)-1
    assert ev['COMMIT'][first][0] < stop <= stop+hold < tx[first][1] < rx[-1][0]
    if strobe:
        assert stop == tx[first][0]+20
    else:
        assert stop+hold < ev['START'][first][0]
    if case == 'queued':
        assert tx[1][0] < stop <= stop+hold < tx[1][1]
    for j, (family, ip) in enumerate(frames, 1):
        token = plan[j-1]
        assert int(token[1]) == family and (ip.dst, ip.src) == replay.HOSTS[family]
        proto = ip.proto if family == 4 else ip.next_header
        commit, _, cookie = ev['COMMIT'][j]
        if token[0] == 'e':
            assert proto == 1 and ip.payload == echoes[j] and cookie == 0
            continue
        assert proto == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, PORT+j)
        pkt = ntp.NtpPacket.parse(segment.payload)
        assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
        assert pkt.extensions == replay.signature(segment.payload[:48], int(token[0] == 's'))
        historical = case == 'history' and j > first
        assert pkt.orig_ts == (stall.CLIENT_RX if historical else NONCE+j) and pkt.recv_ts
        identity = score._ntp(tx[j][2]).identity()
        assert identity == (0, cookie >> 64, cookie & score.MASK)
        sfd, acc = pins[j]
        latency = sfd-rx[j-1][0]
        assert abs((acc-pkt.recv_ts)*1e9/Q - latency) < 40
        t3_time, t3, _, usage = ev['T3'][j-first]
        assert t3_time < commit and pkt.xmit_ts == t3 and usage == (2 if historical else 0)
        ref = first if historical else j
        launch, pin = pins[ref]
        stamp = ev['CAP'][ref][-1]
        if historical:
            assert ev['DEC'][1][6] == (ev['COMMIT'][first][-1] & score.MASK) != 0
            assert ev['NET'][first][0] < rx[j-1][0] and t3 == stamp
        role = 'xleave' if historical else 'target' if j == first else 'recovery'
        yield [case, hold, role, token, stop, commit, sfd, latency, ev['TAKE'][j][0]-sfd,
               ev['CAP'][j][0]-sfd, launch, round((t3-pin)*1e9/Q, 3),
               round((t3-stamp)*1e9/Q, 3), round((stamp-pin)*1e9/Q, 3)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phases', type=int, nargs='+', choices=(8, 21), default=(8, 21))
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns case hold_ns role token stop_ns commit_ns sfd_ns latency_ns '
                    'take_after_sfd_ns capture_after_sfd_ns reference_sfd_ns '
                    't3_pin_ns t3_confirm_ns confirm_pin_ns'.split())
    for phase in args.phases:
        folder = args.work.resolve()/str(phase)
        build(args.rtl.resolve(), folder, phase)
        t2 = None
        for case in ('idle', 'queued', 'capture', 'history'):
            for hold in (0, 10000, 100000):
                lines, plan, echoes = stall.simulate(folder, case, hold, t2)
                result = list(inspect(lines, plan, echoes, case, hold))
                assert len(result) == 2
                if case == 'idle' and hold == 0:
                    t2 = score._events(lines)['COMMIT'][1][-1] & score.MASK
                for row in result:
                    writer.writerow([phase, *row])
                sys.stdout.flush()


if __name__ == '__main__':
    main()
