#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Separate accepted words, scheduled slots, actual MII pins and confirmations."""
import argparse
import csv
from pathlib import Path
import sys
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'stall'))
from positions import build, simulate, samples
from mix import ALL, Q, PORT, NONCE, ntp, replay, score, stimulus, udp, unicast


def inspect(lines, plan, echoes, hold, recovery):
    ev = score._events(lines)
    ((stop, enabled, _),) = samples(lines, 'HOLD')
    stop = int(stop)
    assert samples(lines, 'RESUME') == [[str(stop+hold)]]
    assert not ev['CANCEL']
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))

    def active(t):
        assert not stop < t <= stop+hold, ('TX edge during suspension', t)
        return t-hold if t > stop else t

    # An inhibited slot can contain a purely internal SFD. Decode the pins
    # independently of this signal, with actual gaps between TX edges removed.
    pin_trace = [(int(t), int(x, 16)) for t, x in samples(lines, 'TX')]
    packets = list(unicast(pin_trace))
    rx = list(score._wire(ev['RX'], False))
    words = list(score._packets(ev['WORD'], True))
    slots = len(plan)+1  # includes the unsolicited ARP at boot
    assert len(rx) == len(plan) and len(words) == slots
    assert ev['FINAL'][0][1:] == (slots, slots, 0)
    for name in ('COMMIT', 'START', 'TAKE', 'LAST', 'CAP'):
        assert len(ev[name]) == slots, name
    # The MAC must actually accept every byte, including inhibited slots.
    data = bytearray()
    frames = []
    end = None
    for t, first, word in ev['BYTE']:
        assert bool(first) == (not data) and not word & 1
        if first:
            start = active(t)
            assert end is None or start >= end + 24*40
        else:
            assert active(t) == start + (16+2*len(data))*40
        data.append(word >> 2)
        if word & 2:
            end = start+(16+2*len(data))*40
            frames.append((start, end, bytes(data)))
            data.clear()
    assert len(frames) == slots and not data
    expected_wire, good, bad, confirmed, masked = [], [], [], [], []
    probes = []
    for j, (start, end, raw) in enumerate(frames):
        committed, index, tag = ev['COMMIT'][j]
        assert index == j and words[j] == (committed, raw, False)
        assert crc32(raw[:-4]) == int.from_bytes(raw[-4:], 'little')
        (sfd,) = ev['TAKE'][j]
        assert start + 15*40 == active(sfd)
        assert committed < ev['START'][j][0] < sfd
        cap, sample, fast, stamp = ev['CAP'][j]
        assert 20 < cap-sfd <= 30 and sample == fast and stamp == sample-86
        packet = score._ntp(raw)
        if packet:
            assert packet.identity() == (0, tag >> 64, tag & score.MASK)
            i = packet.dport-PORT
            assert packet.times[0] == NONCE+i and 1 <= i <= len(plan)
            token = plan[i-1]
            assert token == ('s' if packet.key else 'n') + ('6' if packet.v6 else '4')
            assert packet.body[48:] == replay.signature(packet.body[:48], int(bool(packet.key)))
        else:
            assert tag == 0
        # These cases put no commit on the short synchronization boundary.
        # Classify solely by physical pause and pre-existing committed data.
        # Samples occur 5 ns modulo 10. The next TX rising edge
        # follows the falling edge by 20 ns. Two samples and the event
        # detector precede the first recovery decrement.
        restart = stop + hold + 20
        first = restart + 10 - (restart-5) % 10
        boundary = first + 20 + recovery
        assert (first-restart) != 10
        drop = bool(packet and hold and committed < boundary and sfd > stop)
        if drop:
            masked.append(i)
            bad.append((j, tag))
        else:
            if packet:
                probes.append((i, (packet.times[2]-stamp)*1e9/Q))
            good.append((j, tag, stamp))
            confirmed.append((tag << 64) | stamp)
            at, rem = divmod(start-28, 40)
            assert rem == 0
            nibbles = (x for b in score.PREAMBLE + raw for x in (b & 15, b >> 4))
            expected_wire.extend(enumerate(nibbles, at+1))
    assert pin_trace == expected_wire, 'missing, truncated or unexpected physical MII symbols'
    assert [row[1:] for row in ev['DROP']] == bad
    assert len(ev['BAD']) == len(bad) and len(ev['OK']) == len(good)
    assert [row[1:] for row in ev['RETIRE']] == good
    for name in ('SEND', 'LAUNCH', 'ACCEPT', 'NET', 'ACK'):
        assert [row[1] for row in ev[name]] == confirmed, name
    seen = set(masked)
    for family, ip in packets:
        assert (ip.dst, ip.src) == replay.HOSTS[family]
        if (ip.proto if family == 4 else ip.next_header) == 17:
            pkt = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
            assert pkt.sport == 123 and ip.payload[6:8] != bytes(2)
            i = pkt.dport-PORT
            reply = ntp.NtpPacket.parse(pkt.payload)
            assert (reply.mode, reply.stratum, reply.li, reply.orig_ts) == (4, 2, 0, NONCE+i)
        else:
            i = int.from_bytes(ip.payload[6:8], 'big')
            assert ip.payload == echoes[i] and plan[i-1] == 'e'+str(family)
        assert i not in seen
        seen.add(i)
    assert seen == set(range(1, len(plan)+1)) and probes
    worst = max(probes, key=lambda x: abs(x[1]))
    return [int(enabled), len(words), len(echoes), len(probes), len(confirmed),
            len(bad), ' '.join(map(str, masked)), worst[0], round(worst[1], 3)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--v5', action='store_true', help='use the archived v5 directly')
    parser.add_argument('--disable-recovery', action='store_true', help='isolate recovery in a v6 simulation copy')
    parser.add_argument('--recheck', action='store_true')
    args = parser.parse_args()
    folder = args.work.resolve()
    if not args.recheck:
        rtl = args.rtl.resolve()
        if args.disable_recovery:
            assert not args.v5
            old = 'assign quarantine = (gap | recovering);'
            content = rtl.read_text()
            assert content.count(old) == 1
            folder.mkdir(parents=True, exist_ok=True)
            rtl = folder / 'control.v'
            rtl.write_text(content.replace(old, 'assign quarantine = gap;'))
        build(rtl, folder, True)
    recovery = 0 if args.v5 or args.disable_recovery else 4000
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('case hold_ns tx_en commits echoes ntp_out confirmations dropped suppressed_requests worst_request error_ns'.split())
    for name, plan in [
        ('echo4', ['e4'] + ALL * 2 + ['e6'] + ALL),
        ('echo6', ['e6'] + ALL[::-1] * 2 + ['e4'] + ALL[::-1]),
        ('ntp', ALL * 3 + ['e4'] + ALL),
    ]:
        work = folder / name
        work.mkdir(exist_ok=True)
        if not (work / 'sim').exists():
            (work / 'sim').symlink_to(folder / 'sim')
        echoes = stimulus(work / 'mii.hex', plan, 1452, 0)
        for hold in [0, 10000, 40000, 75000, 100000]:
            if args.recheck:
                lines = (work / f'00-{hold}.log').read_text().splitlines()
            else:
                lines = simulate(work, 0, hold)
            values = inspect(lines, plan, echoes, hold, recovery)
            out.writerow([name, hold, *values])
            if recovery:
                assert abs(values[-1]) <= 100, (name, hold, values)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
