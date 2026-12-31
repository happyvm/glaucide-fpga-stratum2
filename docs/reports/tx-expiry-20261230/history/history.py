#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify signed interleaved recovery when an NTP reply expires before SFD."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import subprocess
import sys

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / 'tools/mixed/check_arty_channels.py').is_file())
sys.path.insert(0, str(ROOT / 'docs/reports/tx-expiry-20261230/stall'))
import positions
from positions import HOLD, NONCE, PHASE, PORT, Q, ntp, replace_one, replay, samples, score, udp, unicast

PLANS = dict(seed=(0, 0, 0, 0), chain=(0, 1, 2, 3), retry=(0, 1, 1, 3), promote=(0, 0, 1, 3))
RX = 0x1122334455000000


def build(top, folder):
    positions.build(top, folder, True)
    source = (folder/'tb.sv').read_text()
    source = replace_one(source, 'integer pause_ns, remaining;', '''
  integer pause_ns, remaining, target, commits = 0;
  initial if (!$value$plusargs("target=%d", target)) $fatal(1,"no target");''')
    source = replace_one(source, '    armed <= 1;', '''    begin
      commits <= commits + 1;
      if (commits + 1 == target) armed <= 1;
    end''')
    (folder/'tb.sv').write_text(source)
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)


def simulate(folder, family, plan, target, position, hold, t2, recheck=False):
    log = folder / f'{family}-{plan}-{target}-{position}-{hold}.log'
    if not recheck:
        src, dst = replay.HOSTS[family]
        with (folder/'mii.hex').open('w') as stream:
            stream.write('00\n' * 1500)
            for i, back in enumerate(PLANS[plan], 1):
                body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+i,
                                     orig_ts=t2[back], recv_ts=RX+i if back else 0).build()
                datagram = udp.UdpDatagram(PORT+i, 123, body+replay.signature(body, 1)).build(src, dst)
                replay.packet(stream, family, src, dst, 17, datagram)
                if i < 4:
                    stream.write('00\n' * (3400 if i <= 2 else 1000))
        with log.open('w') as stream:
            subprocess.run(['vvp', '-n', 'sim', '+li=0', '+ticks=3000000', f'+hold={hold}',
                            f'+position={position}', f'+target={target}'], cwd=folder,
                           stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=90)
    return log.read_text().splitlines()


def transport(lines, ev, stop, hold, target, dropped):
    """Match every committed byte with the MAC and every visible TX symbol.
    The internal SFD exists even for a frame with no visible prefix.
    """
    wire = positions.mac_frames(ev, stop, hold)
    pins = [(int(t), int(acc, 16)) for t, acc in samples(lines, 'PIN')]
    words = list(score._packets(ev['WORD'], True))
    assert len(wire) == len(pins) == len(words) == 5
    assert ev['FINAL'][0][1:] == (5, 5, 0)
    for name in 'COMMIT START LAST TAKE CAP'.split():
        assert len(ev[name]) == 5, name
    for name in 'OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[name]) == 5-bool(dropped), name
    assert len(ev['DROP']) == len(ev['EXPIRE']) == len(ev['BAD']) == bool(dropped)
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    def tick(t):
        assert t < stop or t > stop+hold, ('TX edge while stopped', t)
        return t-hold if t > stop else t

    bursts, deliveries = [], {}
    for j, (sfd, end, raw) in enumerate(wire):
        commit, slot, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert slot == j and commit < ev['START'][j][0] < sfd
        assert ev['TAKE'][j] == (sfd,) and pins[j][0] == sfd
        cap, now, fast, stamp = ev['CAP'][j]
        assert cap == third_sys(sfd) and now == fast and stamp == now-86
        assert abs(stamp-pins[j][1]) <= 1
        index, rem = divmod(tick(sfd)-PHASE-20, 40)
        assert rem == 0
        nibbles = [v for byte in score.PREAMBLE+raw for v in (byte & 15, byte >> 4)]
        bursts.append(list(enumerate(nibbles, index+1-15)))
        if j == dropped:
            (bad,), = ev['BAD']
            assert stop < ev['EXPIRE'][0][0] < stop+hold < sfd < bad < end
            assert tick(bad) == tick(ev['LAST'][j][0])+16*40
            assert ev['DROP'] == [(third_sys(bad), j, cookie)]
            continue
        k = len(deliveries)
        ok, win = ev['OK'][k]
        assert tick(ok) == tick(ev['LAST'][j][0])+16*40 and win == 15
        assert ev['RETIRE'][k] == (third_sys(ok), j, cookie, stamp)
        for stage in 'SEND LAUNCH ACCEPT NET ACK'.split():
            assert ev[stage][k][1] == (cookie << 64) | stamp
        net, _, pair, tag, status = ev['NET'][k]
        assert net == ev['ACCEPT'][k][0]+20
        if j:
            assert tag == (1 << 11) | (cookie >> 64) and status == 0x1a
            assert pair == ((cookie & score.MASK) << 64) | stamp
        deliveries[j] = net

    actual = [(int(t), int(v, 16)) for t, v in samples(lines, 'TX')]
    count = len(actual)-sum(len(b) for j, b in enumerate(bursts) if j != target)
    if dropped:
        assert 0 <= count <= 18
    else:
        assert count == len(bursts[target])
    expected = [n for j, b in enumerate(bursts) for n in (b[:count] if j == dropped else b)]
    assert actual == expected
    # Reconstruct the MAC-side datagrams even when the pins suppress a reply.
    frames = list(unicast([n for b in bursts for n in b]))
    assert len(frames) == 4
    return wire, frames, pins, deliveries, count


def inspect(lines, family, plan, target, position, hold, t2):
    ev = score._events(lines)
    assert not ev['CANCEL']
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    (marker,) = samples(lines, 'HOLD')
    stop, enabled, strobe = map(int, marker)
    assert samples(lines, 'RESUME') == [[str(stop+hold)]]
    commit = ev['COMMIT'][target][0]
    assert 0 < stop - 40*position - commit <= 40 and stop % 40 == PHASE
    dropped = target if hold and position < 22 else None
    wire, frames, pins, deliveries, count = transport(lines, ev, stop, hold, target, dropped)
    rx = list(score._wire(ev['RX'], False))
    assert len(rx) == len(ev['DEC']) == len(ev['T3']) == len(ev['END']) == 4
    assert stop+hold < wire[target][1] < rx[target][0]
    offset = stop - (wire[target][0] - (hold if stop < wire[target][0] else 0))
    assert offset == -860+40*position
    assert enabled == int(position >= 7) and strobe == int(position == 22)
    if dropped and position == 0:
        assert count == 0
    replies, results = [], []
    for j, ((ver, ip), back) in enumerate(zip(frames, PLANS[plan], strict=True), 1):
        assert ver == family and (ip.dst, ip.src) == replay.HOSTS[family]
        assert (ip.proto if ver == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, PORT+j)
        pkt = ntp.NtpPacket.parse(segment.payload)
        assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
        assert pkt.extensions == replay.signature(segment.payload[:48], 1)
        sfd, end, raw = wire[j]
        packet = score._ntp(raw)
        cookie = ev['COMMIT'][j][-1]
        assert packet.identity() == (0, cookie >> 64, cookie & score.MASK)
        assert pkt.recv_ts == t2[j] == cookie & score.MASK
        assert ev['DEC'][j-1][6] == t2[back]
        assert abs((pins[j][1]-pkt.recv_ts)*1e9/Q - (sfd-rx[j-1][0])) < 40
        _, t3, selected, usage = ev['T3'][j-1]
        older = plan == 'promote' and j == 3
        hit = older or (back == j-1 and back != 0 and back != dropped)
        assert usage == 2*hit+older and t3 == pkt.xmit_ts
        assert pkt.orig_ts == (RX+j if hit else NONCE+j)
        if hit:
            assert t3 == selected == ev['CAP'][back][-1] and back in deliveries
            assert deliveries[back] < rx[j-1][0]
        elif j != dropped:
            assert abs((t3-pins[j][1])*1e9/Q) < 100
        # A saved context and a confirmed timestamp can temporarily name
        # different replies. Check both identities before every decision.
        _, context, _, pair, previous, _, _ = ev['ROW'][j-1]
        main = t2.index(context & score.MASK) if context >> 65 else 0
        secondary = t2.index(previous & score.MASK) if previous >> 65 else 0
        confirmed = t2.index(pair >> 64)
        assert main == j-1
        assert confirmed == max(k for k in deliveries if k < j)
        if dropped and j > dropped:
            assert t3 != ev['CAP'][dropped][-1] and confirmed != dropped
            assert secondary != dropped
            if j == dropped+1:
                assert main == dropped and pair >> 64 != t2[dropped]
        if hit:
            assert (back == secondary if older else back == main == confirmed)

        replies.append(score.Reply(packet, ev['COMMIT'][j][0], sfd, end, deliveries.get(j),
                                   ev['CAP'][j][-1], j != dropped))
        results.append([j, back, int(hit), int(j != dropped), f'{pkt.recv_ts:016x}', f'{t3:016x}',
                        f'{ev["CAP"][j][-1]:016x}' if j != dropped else '',
                        main, confirmed, secondary, f'{ev["CAP"][j][-1]:016x}'])
    # Model both history ways. A dropped response was saved before commit
    # but is not eligible for the independent confirmation RAM model.
    stats = Counter()
    score._history(ev, replies, stats)
    assert stats['hits'] == sum(r[2] for r in results)
    assert stats['old_hits'] == int(plan == 'promote') and stats['saves'] == 4
    return [[family, plan, target, position, hold, offset, count, *row] for row in results]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--recheck', action='store_true', help='inspect existing logs only')
    args = parser.parse_args()
    folder = args.work.resolve()
    if not args.recheck:
        build(args.rtl.resolve(), folder)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(('family plan target position hold_ns stop_vs_nominal_sfd_ns '
                     'target_nibbles request lookup hit delivered t2 mac_t3 confirmed_sfd '
                     'primary_before confirmed_before secondary_before internal_sfd').split())
    cases = ([('seed', 1, 0, 0), ('chain', 1, 0, 0)]
             + [('chain', j, pos, HOLD) for j in (1, 2) for pos in (0, 21, 22)]
             + [(plan, 2, 0, hold) for plan in ('retry', 'promote') for hold in (0, HOLD)])
    for family in (6, 4):
        t2 = [0]*5
        for case in cases:
            lines = simulate(folder, family, *case, t2, args.recheck)
            if case[0] == 'seed':
                t2 = [0]+[r[5] for r in score._events(lines)['DEC']]
                assert len(set(t2)) == 5
            writer.writerows(inspect(lines, family, *case, t2))
            sys.stdout.flush()


if __name__ == '__main__':
    main()
