#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reproduce an upstream poll contending with a server reply at the MII pins."""
import argparse
import csv
from ipaddress import ip_address
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents
            if (parent / 'tools/mixed/check_arty_channels.py').is_file())
X = ROOT / 'docs/reports/xleave-20261230'
sys.path[:0] = [str(ROOT), str(X)]
import replay
import score
from tools.mixed.check_arty_channels import BOARD, CLIENT, TB, send, unicast
from tools.golden import arp, eth, icmpv6, ntp, udp

NONCE = 0x7766554433000001
PORT = 20701
Q = 1 << 32
UP = ip_address('82.65.124.136').packed
ROUTER = ip_address('192.168.0.1').packed


def build(top, folder, phase):
    source, _ = TB.read_text().split('  initial begin\n    repeat (12)')
    assert source.count('initial begin #8; forever #20 tx') == 1
    source = source.replace('initial begin #8; forever #20 tx', f'initial begin #{phase}; forever #20 tx')
    (folder / 'tb.sv').write_text(source + (HERE / 'collision.svh').read_text())
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', top, 'tb.sv', replay.LEAP, X / 'watch.sv'],
                   cwd=folder, check=True, timeout=60)
    with (folder / 'gateway.hex').open('w') as stream:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, replay.HOSTS[4][1])
        send(stream, eth.ETHERTYPE_ARP, reply.build())


def stimulus(folder, family, signed, loaded):
    with (folder / 'request.hex').open('w') as out:
        if loaded:
            src, dst = replay.HOSTS[6]
            req = icmpv6.Icmpv6Echo(128, 123, 1, bytes(1452)).build(src, dst)
            replay.packet(out, 6, src, dst, 58, req)
        src, dst = replay.HOSTS[family]
        header = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE).build()
        datagram = udp.UdpDatagram(PORT, 123, header + replay.signature(header, signed)).build(src, dst)
        replay.packet(out, family, src, dst, 17, datagram)


def inspect(lines, family, signed, loaded):
    stats = score.verify(lines)
    assert stats['client'] == stats['server'] == stats['saves'] == 1
    assert stats['control'] == 1 + loaded and not stats['hits'] and not stats['rewinds']
    events = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    pins = list(score._wire(events['TX'], True))
    rx = list(score._wire(events['RX'], False))
    assert len(rx) == 2 + loaded
    assert [score._ntp(frame) is not None for _, _, frame in rx] == [False]*(1+loaded) + [True]
    trace = [(int(c), int(n, 16)) for _, c, n in
             (line.split() for line in lines if line.startswith('TX '))]
    frames = list(unicast(trace))
    assert len(frames) == len(pins)-1 == 2 + loaded
    # Match the ARP request and the synthetic gateway reply.
    gateway_req = arp.ArpPacket(arp.OP_REQUEST, BOARD, replay.HOSTS[4][1], bytes(6), ROUTER)
    gateway_ans = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, replay.HOSTS[4][1])
    assert pins[0][2][:-4] == eth.EthFrame(b'\xff'*6, BOARD, eth.ETHERTYPE_ARP,
                                             gateway_req.build()).build(pad=True)
    assert rx[0][2][:-4] == eth.EthFrame(BOARD, CLIENT, eth.ETHERTYPE_ARP,
                                         gateway_ans.build()).build(pad=True)
    records = {}
    for line in lines:
        if line.startswith('COL '):
            _, name, *values = line.split()
            records.setdefault(name, []).append(values)
    assert [x[1] for x in records['LOOK']] == ['0','1']
    (anchor, initial), = records['TIME']
    anchor, initial = int(anchor), int(initial, 16)
    assert pins[0][1] < rx[0][0] < rx[0][1] < anchor < rx[1][0]

    def error(value, sfd):
        # The accumulator is set on a falling edge, then ticks every 10 ns.
        return ((value << 32)-initial) * 1e9 / (1<<64) - (sfd-anchor)

    (confirm, bundle), = records['CONFIRM']
    (_, ram_t1, ram_nonce, pending), = records['END']
    assert int(pending, 16) == 0
    assert len(records['BODY']) == len(pins)
    for (time, size), (_, _, frame), (commit, *_) in zip(records['BODY'], pins, events['COMMIT'], strict=True):
        assert len(frame) == int(size)+4 and int(time) < commit
    for i, (version, ip) in enumerate(frames, 1):
        sfd = pins[i][0]
        stamp = events['CAP'][i][-1]
        assert abs(error(stamp, sfd)) < 15
        if version == 6 and ip.next_header == 58:
            assert loaded and i == 1 and (ip.dst, ip.src) == replay.HOSTS[6]
            assert ip.payload == icmpv6.Icmpv6Echo(129, 123, 1, bytes(1452)).build(ip.src, ip.dst)
            continue
        assert (ip.proto if version == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
        datagram = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        pkt = ntp.NtpPacket.parse(datagram.payload)
        if pkt.mode == 3:
            assert (version, ip.src, ip.dst) == (4, replay.HOSTS[4][1], UP)
            assert datagram.sport >= 49152 and datagram.dport == 123
            assert datagram.payload == ntp.NtpPacket(poll=6, precision=-24, xmit_ts=pkt.xmit_ts).build()
            assert pkt.xmit_ts == int(ram_nonce, 16) != 0 and int(ram_t1, 16) == stamp != 0
            assert int(bundle, 16) == (pkt.xmit_ts << 64) | stamp
            assert int(confirm) == events['NET'][i][0]
            poll_idx = i
            t1_pin = error(stamp, sfd)
        else:
            assert version == family and (ip.dst, ip.src) == replay.HOSTS[family]
            assert (datagram.sport, datagram.dport) == (123, PORT)
            assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
            assert pkt.orig_ts == NONCE and pkt.recv_ts != 0
            assert pkt.extensions == replay.signature(datagram.payload[:48], signed)
            server_idx = i
            t3_err = (pkt.xmit_ts-stamp)*1e9/Q
            t3_pin = error(pkt.xmit_ts, sfd)
            t2_pin = error(pkt.recv_ts, rx[-1][0])
            assert abs(t2_pin) < 40

    (grant, reserved), = records['POLL']
    (server_grant,), = records['REPLY']
    (freeze, queued, held), = records['FREEZE']
    assert int(freeze) == events['T3'][0][0]
    predicted = int(freeze)-20
    client_fcs = int(records['BODY'][poll_idx][0])
    server_commit = events['COMMIT'][server_idx][0]
    poll_commit = events['COMMIT'][poll_idx][0]
    rx_sfd, tx_sfd = rx[-1][0], pins[server_idx][0]
    return (int(grant)-int(freeze), reserved, int(server_grant)-int(freeze),
            held, queued, client_fcs-predicted, poll_commit-server_commit,
            tx_sfd-rx_sfd, server_commit-rx_sfd, tx_sfd-server_commit,
            pins[poll_idx][0]-rx_sfd, int(confirm)-pins[poll_idx][0],
            *(round(e, 3) for e in (t3_err, t3_pin, t2_pin, t1_pin)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phase', type=int, default=8, choices=range(40))
    modes = dict(n4=860, s4=1260, n6=1020, s6=1430)
    cases = dict(duel=0, overtake=70, early=-300, late=400, edge=48)
    parser.add_argument('--modes', nargs='+', choices=list(modes), default=['s6', 'n4', 's4', 'n6'])
    parser.add_argument('--cases', nargs='+', choices=list(cases), default=['duel', 'overtake', 'early', 'late'])
    parser.add_argument('--max-error-ns', type=float)
    args = parser.parse_args()
    selected = {'overtake': {'s6'}, 'edge': {'s4', 'n6'}}
    if not any(set(args.modes) & selected.get(case, set(modes)) for case in args.cases):
        parser.error('overtake requires s6, edge requires s4 or n6')
    folder = args.work.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    build(args.rtl.resolve(), folder, args.phase)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(('mode phase case echo countdown poll_grant_minus_t3_ns reserved_at_poll '
                     'server_grant_minus_t3_ns reserved_at_t3 queued_cycles '
                     'poll_body_minus_prediction_ns poll_commit_minus_server_ns latency_ns '
                     'rx_commit_ns commit_tx_ns poll_sfd_minus_rx_ns confirm_minus_poll_sfd_ns '
                     't3_error_ns t3_pin_ns t2_pin_ns t1_pin_ns').split())
    ok = True
    for scenario in args.cases:
        for mode in args.modes:
            if scenario in selected and mode not in selected[scenario]:
                continue
            family, signed = int(mode[1]), int(mode[0]=='s')
            for loaded in (0, 1):
                count = modes[mode] + cases[scenario]
                # 8 preamble + 1518 frame + 12 IFG bytes, 8 SYS clocks per byte.
                count += loaded*12304
                stimulus(folder, family, signed, loaded)
                log = folder / f'{mode}-{scenario}-{loaded}.log'
                with log.open('w') as stream:
                    subprocess.run(['vvp', '-n', 'sim', '+li=0', '+ticks=4000000',
                                    f'+countdown={count}', *(['+echo'] if loaded else []),
                                    *(['+edge'] if scenario == 'edge' else [])],
                                   cwd=folder, stdout=stream, stderr=subprocess.STDOUT,
                                   check=True, timeout=60)
                lines = log.read_text().splitlines()
                row = inspect(lines, family, signed, loaded)
                if scenario == 'edge':
                    meta, = (line.split()[2] for line in lines if line.startswith('COL META '))
                    poll, = (line.split()[2] for line in lines if line.startswith('COL POLL '))
                    assert meta == poll, ('missed simultaneous grant', meta, poll)
                writer.writerow([mode, args.phase, scenario, loaded, count, *row])
                sys.stdout.flush()
                if args.max_error_ns is not None and abs(row[-4]) > args.max_error_ns:
                    ok = False
    if not ok:
        raise SystemExit('T3 threshold exceeded')


if __name__ == '__main__':
    main()
