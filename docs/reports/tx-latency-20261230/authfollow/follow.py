#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the first service request after a 197-cycle IPv6 signed poll."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / 'tools/mixed/check_arty_channels.py').is_file())
REPORT = ROOT / 'docs/reports/tx-latency-20261230'
sys.path[:0] = [str(REPORT / 'authpoll'), str(REPORT / 'up'), str(ROOT)]
import authpoll
import collision
from collision import BOARD, CLIENT, NONCE, PORT, Q, TB, replay, score, send, unicast
from tools.golden import eth, icmpv6, ipv6, ntp, udp
from tools.mixed.check_server_cmac import mac

PEER = ipv6.addr('fe80::99')
LOCAL = replay.HOSTS[6][1]
SIGNED6 = 'f43c6d4e72c73ffa4e5d80a7eb79a867e32b5210df480bba3f5573e297835730'


def build(folder, source, phase, budget):
    folder.mkdir(parents=True, exist_ok=True)
    authpoll.bench(folder, True)
    template = (folder / 'collision.svh').read_text()
    template = authpoll.unique(template, '3800 : 950', '4600 : 1700')
    template = authpoll.unique(template, '    queued_q<=dut.core.lat.queued;',
                               '''    queued_q<=dut.core.lat.queued;
    if (dut.core.route.take) $display("COL AHEAD %0d %0d",$time,dut.core.route.ahead);''')
    if budget != 192:
        # Negative controls change only the delay assigned to a signed IPv6 poll.
        (arbiter,) = re.findall(r'(?ms)^module arty_top_core_uarb6\(.*?^endmodule\n', source)
        changed = authpoll.unique(arbiter, "signed_w ? 8'b11000000", f"signed_w ? 8'b{budget:08b}")
        source = authpoll.unique(source, arbiter, changed)
        template = authpoll.unique(template, 'uarb6.poll!==192', f'uarb6.poll!=={budget}')
    path = folder / 'instrumented.v'
    path.write_text(source)
    base, _ = TB.read_text().split('  initial begin\n    repeat (12)')
    base = authpoll.unique(base, 'initial begin #8; forever #20 tx', f'initial begin #{phase}; forever #20 tx')
    (folder / 'tb.sv').write_text(base + template)
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(path),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', path, 'tb.sv', replay.LEAP, collision.X / 'watch.sv'],
                   cwd=folder, check=True, timeout=60)
    na = icmpv6.NeighborAdvertisement(PEER, options=[(icmpv6.OPT_TLLA, CLIENT)])
    packet = ipv6.IPv6Packet(PEER, LOCAL, 58, na.build(PEER, LOCAL), hop_limit=255)
    with (folder / 'gateway.hex').open('w') as stream:
        send(stream, eth.ETHERTYPE_IPV6, packet.build())


def stimulate(folder, mode, echo, gap):
    collision.stimulus(folder, 6, 1, echo)
    family = int(mode[1])
    src, dst = replay.HOSTS[family]
    header = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+1).build()
    body = header + replay.signature(header, int(mode[0] == 's'))
    with (folder / 'request.hex').open('a') as out:
        out.write('00\n' * gap)
        replay.packet(out, family, src, dst, 17, udp.UdpDatagram(PORT+1, 123, body).build(src, dst))
    log = folder / f'{mode}-{echo}-{gap}.log'
    with log.open('w') as stream:
        subprocess.run(['vvp', '-n', 'sim', '+li=0', '+ticks=4000000',
                        f'+countdown={1500 + echo*12304}', *(['+echo'] if echo else [])],
                       cwd=folder, check=True, timeout=60, stdout=stream, stderr=subprocess.STDOUT)
    return log.read_text().splitlines()


def inspect(lines, budget, mode, echo, gap):
    stats = score.verify(lines)
    assert stats['client'] == 1 and stats['server'] == stats['saves'] == 2
    assert stats['control'] == 1 + echo and not stats['hits'] and not stats['rewinds']
    events = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    pins = list(score._wire(events['TX'], True))
    rx = list(score._wire(events['RX'], False))
    assert len(rx) == 3 + echo and len(pins) == 4 + echo
    assert rx[-1][0] - rx[-2][0] == 12320 + gap*40
    trace = [(int(c), int(n, 16)) for _, c, n in
             (line.split() for line in lines if line.startswith('TX '))]
    frames = list(unicast(trace))
    assert len(frames) == len(pins)-1
    group = ipv6.solicited_node(PEER)
    ns = icmpv6.NeighborSolicitation(PEER, [(icmpv6.OPT_SLLA, BOARD)])
    packet = ipv6.IPv6Packet(LOCAL, group, 58, ns.build(LOCAL, group), hop_limit=255)
    assert pins[0][2][:-4] == eth.EthFrame(ipv6.multicast_mac(group), BOARD,
                                           eth.ETHERTYPE_IPV6, packet.build()).build()
    records = {}
    for line in lines:
        if line.startswith('COL '):
            _, name, *values = line.split()
            records.setdefault(name, []).append(values)
    assert [x[1] for x in records['LOOK']] == ['0','1']
    (anchor, initial), = records['TIME']
    anchor, initial = int(anchor), int(initial, 16)

    def pin_error(value, sfd):
        return ((value << 32)-initial) * 1e9 / (1<<64) - (sfd-anchor)

    (confirm, bundle), = records['CONFIRM']
    (_, ram_t1, ram_nonce, pending), = records['END']
    assert int(pending, 16) == 0
    errors = []
    poll = 2 + echo
    for i, (version, ip) in enumerate(frames, 1):
        sfd = pins[i][0]
        stamp = events['CAP'][i][-1]
        assert abs(pin_error(stamp, sfd)) < 15
        if echo and i == 1:
            assert version == 6 and ip.next_header == 58 and (ip.dst, ip.src) == replay.HOSTS[6]
            assert ip.payload == icmpv6.Icmpv6Echo(129, 123, 1, bytes(1452)).build(ip.src, ip.dst)
            continue
        assert (ip.proto if version == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
        datagram = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        pkt = ntp.NtpPacket.parse(datagram.payload)
        if i == poll:
            assert (version, ip.src, ip.dst) == (6, LOCAL, PEER)
            assert datagram.sport >= 49152 and datagram.dport == 123
            header = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=pkt.xmit_ts).build()
            assert datagram.payload == header + (1).to_bytes(4, 'big') + mac(header, 1)
            assert pkt.xmit_ts == int(ram_nonce, 16) != 0 and int(ram_t1, 16) == stamp != 0
            assert int(bundle, 16) == (pkt.xmit_ts << 64) | stamp
            assert int(confirm) == events['NET'][i][0]
            t1_pin = pin_error(stamp, sfd)
        else:
            index = len(errors)
            expected = ('s6', mode)[index]
            assert version == int(expected[1]) and (ip.dst, ip.src) == replay.HOSTS[version]
            assert (datagram.sport, datagram.dport) == (123, PORT+index)
            assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
            assert pkt.orig_ts == NONCE+index and pkt.recv_ts != 0
            assert pkt.extensions == replay.signature(datagram.payload[:48], int(expected[0]=='s'))
            assert abs(pin_error(pkt.recv_ts, rx[-2+index][0])) < 40
            errors.append((pkt.xmit_ts-stamp)*1e9/Q)
            last_pin = pin_error(pkt.xmit_ts, sfd)

    (grant, reserved), = records['POLL']
    grant = int(grant)
    assert not int(reserved) and records['BUSY'] == [[str(grant), '1']]
    take, = [int(t) for t, port in records['UDP6'] if port == '123']
    assert take == grant + 300 and int(records['LAST6'][0][0]) == grant + 280
    assert len(records['BODY']) == len(pins)
    poll_fcs = int(records['BODY'][poll][0])
    assert poll_fcs == grant + 197*20
    (_, _), (meta, delay) = records['AHEAD']
    meta, delay = int(meta), int(delay)
    dec = events['DEC'][-1][0]
    predict = events['T3'][-1][0]-20
    assert dec < meta <= predict
    assert delay == max(0, budget - (meta-grant)//20)
    assert all((t-grant)%20 == 0 for t in (meta, predict, dec))
    return [(dec-grant)//20, (meta-grant)//20, delay, (predict-grant)//20,
            (predict-poll_fcs)//20, pins[-1][0]-rx[-1][0],
            *(round(e, 3) for e in (*errors, last_pin, t1_pin))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('donor', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phase', type=int, default=8, choices=range(40))
    parser.add_argument('--controls', action='store_true')
    args = parser.parse_args()
    source = authpoll.instrument(args.top.read_text(), args.donor.read_text())
    source = authpoll.ipv6.address(source, authpoll.unique)
    if sha256(source.encode()).hexdigest() != SIGNED6:
        parser.error('expected the IPv6 simulation profile of authpoll')
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(('budget phase second echo extra_nibbles decision_cycle meta_cycle delay_cycles '
                     'prediction_cycle after_poll_fcs_cycles latency_ns t3_first_ns t3_second_ns '
                     'second_pin_ns t1_pin_ns').split())
    budgets = [188, 187] if args.controls else [192]
    checks = [('n4',0)] if args.controls else ([(m,0) for m in ['n4','n6','s4','s6']]
                                                + [('n4',g) for g in range(8,14)])
    for budget in budgets:
        folder = args.work.resolve()/str(budget)
        build(folder, source, args.phase, budget)
        for mode, gap in checks:
            for echo in (0, 1):
                lines = stimulate(folder, mode, echo, gap)
                row = inspect(lines, budget, mode, echo, gap)
                writer.writerow([budget, args.phase, mode, echo, gap, *row])
                sys.stdout.flush()
                assert abs(row[-4]) <= 100
                if budget == 187:
                    assert row[4] == -1 and row[-3] < -12000
                else:
                    assert row[4] >= 0 and abs(row[-3]) <= 100


if __name__ == '__main__':
    main()
