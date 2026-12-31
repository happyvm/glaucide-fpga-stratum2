#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Track classic T3 tagging from server to SFD and MII pins."""
import argparse
from collections import Counter
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tx-expiry-20261230/history'))
from history import RX, NONCE, PORT, positions, ntp, replay, score, udp, unicast

PLANS = dict(seed=(0, 0, 0, 0), main=(0, 1, 0, 3), old=(0, 0, 1, 0))


def build(top, folder):
    folder.mkdir(parents=True, exist_ok=True)
    positions.build(top, folder, True)
    (folder/'tb.sv').write_text(positions.TB.read_text())
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-s', 'mode_watch', '-o', 'sim', top, 'tb.sv', 'leap.sv', 'watch.sv',
                    HERE/'mode.sv'], cwd=folder, check=True, timeout=60)


def simulate(folder, family, key, plan, stall, t2, recheck=False):
    log = folder / f'{family}-{key}-{plan}-{stall}.log'
    if not recheck:
        src, dst = replay.HOSTS[family]
        with (folder/'mii.hex').open('w') as stream:
            stream.write('00\n' * 1500)
            for i, back in enumerate(PLANS[plan], 1):
                body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+i,
                                     orig_ts=t2[back], recv_ts=RX+i if back else 0).build()
                datagram = udp.UdpDatagram(PORT+i, 123, body+replay.signature(body, key)).build(src, dst)
                replay.packet(stream, family, src, dst, 17, datagram)
                if i < 4:
                    stream.write('00\n' * 1000)
        with log.open('w') as stream:
            subprocess.run(['vvp', '-n', 'sim', '+li=0', '+ticks=3000000', *(['+stall'] if stall else [])],
                           cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=90)
    return score._events(log.read_text().splitlines())


def transport(ev, dropped):
    """Match store, internal MAC and pin traces, including the muted prefix."""
    mac = positions.mac_frames(ev, 0, 0)
    words = list(score._packets(ev['WORD'], True))
    assert len(mac) == len(words) == 5 and ev['FINAL'][0][1:] == (5, 5, 0)
    for name in 'COMMIT START LAST TAKE PIN CAP FCS CROSS STORE HEAD'.split():
        assert len(ev[name]) == 5, name
    for name in 'OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[name]) == 5-bool(dropped), name
    for name in 'DROP EXPIRE BAD'.split():
        assert len(ev[name]) == bool(dropped), name
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    delivered, symbols, complete = {}, [], []
    for j, (sfd, end, raw) in enumerate(mac):
        commit, wp, cookie = ev['COMMIT'][j]
        assert words[j] == (commit, raw, False)
        assert wp == j and commit < ev['START'][j][0] < sfd
        assert ev['TAKE'][j] == (sfd,) and ev['PIN'][j][0] == sfd
        cap, now, fast, stamp = ev['CAP'][j]
        assert cap == third_sys(sfd) and now == fast and stamp == now-86
        assert abs(stamp-ev['PIN'][j][1]) <= 1
        data = [v for byte in score.PREAMBLE+raw for v in (byte & 15, byte >> 4)]
        complete.extend(enumerate(data, sfd//40-15))
        if j == dropped:
            data = data[:18]
        symbols.extend((sfd+40*(k-15), nibble | 16 | (32 if k == 15 else 0))
                       for k, nibble in enumerate(data))
        symbols.append((sfd+40*(len(data)-15), 0))
        resolved = ev['LAST'][j][0] + 16*40
        assert cap < resolved < end
        if j == dropped:
            assert ev['EXPIRE'] == [(cap,)] and ev['BAD'] == [(resolved,)]
            assert ev['DROP'] == [(third_sys(resolved), j, cookie)]
            continue
        k = len(delivered)
        assert ev['OK'][k] == (resolved, 15)
        assert ev['RETIRE'][k] == (third_sys(resolved), j, cookie, stamp)
        for stage in 'SEND LAUNCH ACCEPT NET ACK'.split():
            assert ev[stage][k][1] == (cookie << 64) | stamp
        net, _, pair, tag, status = ev['NET'][k]
        assert net == ev['ACCEPT'][k][0]+20
        if j:
            assert tag == (1 << 11) | (cookie >> 64) and status == 0x1a
            assert pair == ((cookie & score.MASK) << 64) | stamp
        delivered[j] = net
    assert ev['TX'] == symbols, 'pin trace'
    frames = list(unicast(complete))
    assert len(frames) == 4
    return mac, frames, delivered


def inspect(ev, family, key, plan, stall, t2):
    # Classical request 3 waits for interleaved reply 2 in main. For old,
    # request 3 retrieves reply 1 from the secondary bank while 2 is held.
    dropped = (3 if plan == 'main' else 2) if stall else None
    mac, frames, delivered = transport(ev, dropped)
    for stage in 'DEC ADMIT T3 MODE END'.split():
        assert len(ev[stage]) == 4, stage
    assert not ev['CANCEL'] and all(t < ev['RX'][0][0] for t, in ev['EPOCH'])
    assert len(ev['BLOCK']) == len(ev['RELEASE']) == stall
    if stall:
        (block, held), = ev['BLOCK']
        (release, saved), = ev['RELEASE']
        assert held == saved == ev['FCS'][2][-1]
        assert block == ev['FCS'][2][0]+10 < ev['ADMIT'][2][0] < ev['T3'][2][0] < release
        assert release+10 == ev['CROSS'][2][0]
    # One sample every NET falling edge, before, during and after backpressure.
    levels = dict(ev['REG'])
    assert len(levels) == len(ev['REG'])
    tails = [(t, word) for t, word, flags in ev['WORD'] if flags == 2]
    replies, results = [], []
    for j, ((ver, ip), back) in enumerate(zip(frames, PLANS[plan], strict=True), 1):
        assert ver == family and (ip.dst, ip.src) == replay.HOSTS[family]
        assert (ip.proto if ver == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (segment.sport, segment.dport) == (123, PORT+j)
        pkt = ntp.NtpPacket.parse(segment.payload)
        assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
        assert pkt.extensions == replay.signature(segment.payload[:48], key)
        sfd, end, raw = mac[j]
        packet = score._ntp(raw)
        commit, slot, cookie = ev['COMMIT'][j]
        assert packet.identity() == (0, cookie >> 64, cookie & score.MASK)
        assert pkt.recv_ts == t2[j] == cookie & score.MASK
        assert ev['DEC'][j-1][6] == t2[back]
        t, t3, selected, usage = ev['T3'][j-1]
        hit = int(back != 0 and back != dropped)
        classic = 1-hit
        assert usage == 2*hit + int(hit and plan == 'old') and t3 == pkt.xmit_ts
        assert pkt.orig_ts == (RX+j if hit else NONCE+j)
        if hit:
            assert back in delivered and t3 == selected == ev['CAP'][back][-1]
        assert ev['MODE'][j-1] == (t, 0, hit)
        until = ev['T3'][j][0] if j < 4 else ev['FINAL'][0][0]
        assert all(levels[k] == classic for k in range(t+10, until, 20)), 'classic_t3'
        fcs, at_fcs, realtime, n2, word = ev['FCS'][j]
        assert ev['ADMIT'][j-1][0] < t < ev['END'][j-1][0] < fcs < until
        assert (at_fcs, realtime, n2) == (classic, 1, 1)
        assert word & 63 == (12 << 2) | 2 and (word >> 6) & 65535 == classic
        cross, live, transferred = ev['CROSS'][j]
        assert live == classic ^ int(stall and j == 2)
        assert fcs < cross < commit < sfd and transferred == word
        assert tails[j] == (commit, word)
        lower = (t3-343) & score.MASK
        assert ev['STORE'][j] == (commit, word, classic, t3, lower, slot)
        cap, now, _, stamp = ev['CAP'][j]
        elapsed = (now-lower) & score.MASK
        outside = int(elapsed > 858)
        assert outside == int(hit or j == dropped)
        reject = int(j == dropped)
        assert ev['HEAD'][j] == (cap, slot, (classic << 64) | lower, 1, outside,
                                 0, reject, reject, 0, elapsed)
        if classic and not reject:
            assert abs(t3-ev['PIN'][j][1]) <= 429
        replies.append(score.Reply(packet, commit, sfd, end, delivered.get(j), stamp, not reject))
        results.append((family, key, plan, stall, j, back, usage, t, fcs, cross, commit, sfd, cap,
                        at_fcs, live, ev['STORE'][j][2], ev['HEAD'][j][2] >> 64, outside, reject,
                        f'{t3:016x}', f'{stamp:016x}'))
    stats = Counter()
    score._history(ev, replies, stats)
    assert stats['old_hits'] == int(plan == 'old') and stats['saves'] == 4
    return results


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
    writer.writerow(('family key plan stall request lookup usage at40_ns fcs_ns cross_ns commit_ns '
                     'sfd_ns capture_ns classic_fcs live_cross classic_store classic_head outside '
                     'reject t3 internal_sfd').split())
    for family in (4, 6):
        for key in (0, 1):
            t2 = [0]*5
            for plan, stall in [('seed', 0), ('main', 0), ('main', 1), ('old', 0), ('old', 1)]:
                ev = simulate(folder, family, key, plan, stall, t2, args.recheck)
                if plan == 'seed':
                    t2 = [0]+[r[5] for r in ev['DEC']]
                    assert len(set(t2)) == 5
                writer.writerows(inspect(ev, family, key, plan, stall, t2))
                sys.stdout.flush()


if __name__ == '__main__':
    main()
