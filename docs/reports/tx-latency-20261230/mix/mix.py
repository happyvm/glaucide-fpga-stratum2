#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the split-clock Arty RTL at MII pins with mixed, full-rate bursts."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / 'tools/mixed/check_arty_channels.py').is_file())
X = ROOT / 'docs/reports/xleave-20261230'
sys.path[:0] = [str(ROOT), str(X)]
import replay
import score
from tools.mixed.check_arty_channels import TB, unicast
from tools.golden import icmp, icmpv6, ntp, udp

NONCE = 0x7766554433000000
PORT = 20700
Q = 1 << 32
# Payload family is the final digit. e = ICMP, n = normal, s = signed.
ALL = ['n4', 's6', 'n6', 's4']
CASES = {
    'idle': (ALL, 0, 1000),
    'cross': (['e6', 's4', 'e4', 'n6', 'e6', 's6', 'e4', 'n4', 'e6'], 1452, 0),
    'train': (['e4'] + ALL * 3 + ['e6'] + ALL, 1452, 0),
    'ntp': (ALL * 4, 0, 0),
    'signed': (['s4', 's6'] * 8, 0, 0),
    'short': (['e4', 's4', 'e6', 's6', 'e6', 'n4', 'e4', 'n6'] * 3, 32, 0),
    'tail': (['s4', 'e4', 's6', 'e4', 'n4', 'e4', 'n6', 'e4'], 1452, 0),
}


def build(top, folder, phase):
    source = TB.read_text()
    assert source.count('initial begin #8; forever #20 tx') == 1
    source = source.replace('initial begin #8; forever #20 tx', f'initial begin #{phase}; forever #20 tx')
    (folder / 'tb.sv').write_text(source)
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', replay.LEAP, X / 'watch.sv'],
                   cwd=folder, check=True, timeout=60)


def stimulus(path, plan, size, gap):
    echoes = {}
    with path.open('w') as stream:
        stream.write('00\n' * 1500)
        for i, token in enumerate(plan, 1):
            family = int(token[1])
            src, dst = replay.HOSTS[family]
            if token[0] == 'e':
                payload = bytes((x + i) % 251 for x in range(size))
                if family == 4:
                    data = icmp.IcmpEcho(8, 123, i, payload).build()
                    echoes[i] = icmp.IcmpEcho(0, 123, i, payload).build()
                    proto = 1
                else:
                    data = icmpv6.Icmpv6Echo(128, 123, i, payload).build(src, dst)
                    echoes[i] = icmpv6.Icmpv6Echo(129, 123, i, payload).build(dst, src)
                    proto = 58
            else:
                body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+i).build()
                body += replay.signature(body, int(token[0] == 's'))
                data = udp.UdpDatagram(PORT+i, 123, body).build(src, dst)
                proto = 17
            replay.packet(stream, family, src, dst, proto, data)
            stream.write('00\n' * gap)
        # 472 us, including the 1,800 RX cycles in the standard bench.
        stream.write('00\n' * 10000)
    return echoes


def inspect(lines, plan, echoes):
    events = score._events(lines)
    trace = [(int(c), int(n, 16)) for _, c, n in
             (line.split() for line in lines if line.startswith('TX '))]
    frames = list(unicast(trace))
    pins = list(score._wire(events['TX'], True))
    rx = list(score._wire(events['RX'], False))
    assert len(rx) == len(plan)
    assert len(pins) == len(events['CAP'])
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    unicast_pins = [j for j, (_, _, raw) in enumerate(pins) if not raw[0] & 1]
    result = {}
    for k, (j, (family, ip)) in enumerate(zip(unicast_pins, frames, strict=True), 1):
        assert (ip.dst, ip.src) == replay.HOSTS[family]
        sfd = pins[j][0]
        stamp = events['CAP'][j][-1]
        commit = events['COMMIT'][j][0]
        if (ip.proto if family == 4 else ip.next_header) == 17:
            assert ip.payload[6:8] != bytes(2)
            datagram = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
            i = datagram.dport - PORT
            assert datagram.sport == 123 and 1 <= i <= len(plan)
            token = plan[i-1]
            assert token in ('n'+str(family), 's'+str(family))
            pkt = ntp.NtpPacket.parse(datagram.payload)
            assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
            assert pkt.orig_ts == NONCE+i and pkt.recv_ts != 0
            assert pkt.extensions == replay.signature(datagram.payload[:48], int(token[0] == 's'))
            assert abs((stamp-pkt.recv_ts)*1e9/Q - (sfd-rx[i-1][0])) < 40
            error = round((pkt.xmit_ts-stamp)*1e9/Q, 3)
        else:
            assert (ip.proto if family == 4 else ip.next_header) == (1 if family == 4 else 58)
            i = int.from_bytes(ip.payload[6:8], 'big')
            assert plan[i-1] == 'e'+str(family) and ip.payload == echoes[i]
            error = ''
        assert i not in result, ('duplicate', i)
        result[i] = (k, sfd-rx[i-1][0], commit-rx[i-1][0], sfd-commit, error)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--cases', nargs='+', choices=list(CASES), default=list(CASES))
    parser.add_argument('--phase', type=int, default=8, choices=range(40))
    parser.add_argument('--max-error-ns', type=float)
    args = parser.parse_args()
    folder = args.work.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    build(args.rtl.resolve(), folder, args.phase)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('case phase request token reply latency_ns rx_commit_ns commit_tx_ns t3_error_ns'.split())
    ok = True
    for case in args.cases:
        work = folder / case
        work.mkdir(exist_ok=True)
        plan, size, gap = CASES[case]
        echoes = stimulus(work / 'mii.hex', plan, size, gap)
        log = work / 'run.log'
        with log.open('w') as stream:
            subprocess.run(['vvp', folder / 'sim', '+li=0', '+ticks=3000000'],
                           cwd=work, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=120)
        lines = log.read_text().splitlines()
        result = inspect(lines, plan, echoes)
        for i, token in enumerate(plan, 1):
            writer.writerow([case, args.phase, i, token, *result.get(i, ('',)*5)])
        sys.stdout.flush()
        for letter in ('n', 's', 'e'):
            selected = [i for i in range(1, len(plan)+1) if plan[i-1][0] == letter]
            if not selected:
                continue
            rows = [result[i] for i in selected if i in result]
            max_delay = max([row[1] for row in rows], default=0)
            max_error = max([abs(row[-1]) for row in rows if row[-1] != ''], default=0)
            print(f'{case} {letter} {len(rows)}/{len(selected)} max_latency={max_delay}ns '
                  f'max_abs_error={max_error}ns', file=sys.stderr)
            if args.max_error_ns is not None and max_error > args.max_error_ns:
                ok = False
        if len(result) != len(plan):
            ok = False
            continue
        stats = score.verify(lines)
        assert not stats['client'] and not stats['hits'] and not stats['rewinds']
        assert stats['server'] == stats['saves'] == len(plan)-len(echoes)
    if not ok:
        raise SystemExit('missing replies or T3 threshold exceeded')


if __name__ == '__main__':
    main()
