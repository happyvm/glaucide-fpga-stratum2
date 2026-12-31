#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay minimum-IFG NS, ARP and NTP requests on the compact Arty MII top."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'arp'))
import arp_bench as bench
from arp_bench import BOARD, CLIENT, KEY, NONCE, PORT, Q, arp, eth, ipv6, launch, ntp, replay, score, send, udp
from tools.golden import icmpv6

# Every NTP class has an immediate NS successor. Also exercise NS pairs,
# ARP pairs and both orders of the two neighbour protocols.
PLAN = ('s6 ns a n6 ns ns a s4 ns a n4 ns a a s6 a ns n4 n6 s4 '
        'ns s6 a n4 ns a s4 a ns n6 a ns ns n6 a a s4 n4 s6 ns').split()
bench.MONITOR += """
  always @(posedge net) if (!rst) begin
    if (dut.core.ic6r_tx_valid && dut.core.ic6r_tx_ready)
      $display("X02 NA_QUEUE %0d", $time);
    if (dut.core.ic6r_rx_valid && dut.core.ic6r_rx_ready)
      $display("X02 NA_GRANT %0d %h", $time, dut.core.reserve);
  end
"""


def neighbor(i):
    return replay.addresses(6, i)


def request(i, token):
    if token == 'ns':
        src, target = neighbor(i)
        dst = ipv6.solicited_node(target)
        ns = icmpv6.NeighborSolicitation(target, [(icmpv6.OPT_SLLA, CLIENT)])
        ip = ipv6.IPv6Packet(src, dst, 58, ns.build(src, dst), hop_limit=255)
        return eth.ETHERTYPE_IPV6, ip.build(), ipv6.multicast_mac(dst)
    if token == 'a':
        msg = arp.ArpPacket(arp.OP_REQUEST, CLIENT, bench.address(i), bytes(6), replay.HOSTS[4][1])
        return eth.ETHERTYPE_ARP, msg.build(), b'\xff' * 6
    family = int(token[1])
    src, dst = replay.HOSTS[family]
    body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+i).build()
    data = udp.UdpDatagram(PORT+i, 123, body + replay.signature(body, KEY[token])).build(src, dst)
    if family == 4:
        return eth.ETHERTYPE_IPV4, bench.ipv4.IPv4Packet(src, dst, 17, data).build(), BOARD
    return eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 17, data).build(), BOARD


def simulate(folder, case):
    with (folder/'mii.hex').open('w') as stream:
        stream.write('00\n' * 1500)
        for i, token in enumerate(PLAN, 1):
            send(stream, *request(i, token))
    args = ['+poll=0'] if case == 'poll' else []
    log = folder / f'{case}.log'
    with log.open('w') as out:
        subprocess.run(['vvp', 'sim', '+li=0', '+ticks=3000000', *args], cwd=folder, stdout=out,
                       check=True, timeout=180)
    return log.read_text().splitlines()


def identify(raw, cookie):
    frame = eth.EthFrame.parse(raw[:-4])
    if frame.ethertype == eth.ETHERTYPE_IPV6:
        ip = ipv6.IPv6Packet.parse(frame.payload)
        if ip.next_header == 58:
            i = ip.dst[-1] - replay.HOSTS[6][0][-1]
            assert 1 <= i <= len(PLAN) and PLAN[i-1] == 'ns'
            peer, target = neighbor(i)
            na = icmpv6.NeighborAdvertisement(target, options=[(icmpv6.OPT_TLLA, BOARD)])
            assert not cookie and (frame.dst, frame.src) == (CLIENT, BOARD)
            assert icmpv6.NeighborAdvertisement.parse(ip.src, ip.dst, ip.payload) == na
            expected = ipv6.IPv6Packet(target, peer, 58, na.build(target, peer), hop_limit=255)
            assert frame.payload == expected.build(), (i, frame.payload.hex(), expected.build().hex())
            return 6, i, None
    return bench.identify(raw, cookie, PLAN)


def inspect(lines, case, guarded):
    ev = score._events(lines)
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    pins = [(int(t), int(acc, 16)) for t, acc in launch.samples(lines, 'PIN')]
    tx = launch.transport(ev, pins, -1, 0)
    rx = list(score._wire(ev['RX'], False))
    expected = len(PLAN) + 1 + (case == 'poll')
    assert len(rx) == len(PLAN) == 40
    assert PLAN.count('ns') == PLAN.count('a') == 12 and all(PLAN.count(t) == 4 for t in KEY)
    assert len(tx) == len(ev['GRANT']) == len(ev['FCS']) == expected
    assert len(ev['POLL']) == (case == 'poll') and not ev['CANCEL']
    for i, (sfd, _, raw) in enumerate(rx, 1):
        kind, payload, dst = request(i, PLAN[i-1])
        assert raw[:-4] == eth.EthFrame(dst, CLIENT, kind, payload).build(pad=True)
        if i > 1:
            assert sfd - 15*40 - rx[i-2][1] == 24*40
    ntp_indices = [i for i, t in enumerate(PLAN, 1) if t in KEY]
    ns_indices = [i for i, t in enumerate(PLAN, 1) if t == 'ns']
    for name in ('META', 'ROUTE', 'T3', 'READY', 'DEC'):
        assert len(ev[name]) == len(ntp_indices), name
    assert len(ev['NA_QUEUE']) == len(ev['NA_GRANT']) == len(ns_indices)
    assert sum(len(ev[f'HDR{f}']) for f in [0, 4, 6]) == expected
    headers = {f: iter(ev[f'HDR{f}']) for f in [0, 4, 6]}
    rows = []
    for j, (sfd, _, raw) in enumerate(tx):
        commit, _, cookie = ev['COMMIT'][j]
        family, i, pkt = identify(raw, cookie)
        grant, winner, reserved = ev['GRANT'][j]
        hdr, _ = next(headers[family])
        fcs, = ev['FCS'][j]
        assert winner == family and hdr < grant < fcs < commit < sfd
        if not j:
            assert not family and not i  # boot ARP
            continue
        if j > 1:
            assert sfd - 15*40 - tx[j-1][1] == 24*40, ('TX IFG', j)
        token = PLAN[i-1] if i else 'gw'
        source = rx[i-1][0] if i else ev['POLL'][0][0]
        assert source < hdr
        queued = admitted = t3_out = ready = error = None
        if token == 'ns':
            k = ns_indices.index(i)
            queued, = ev['NA_QUEUE'][k]
            admitted, held = ev['NA_GRANT'][k]
            assert source < queued < admitted < hdr and not held
        elif pkt:
            k = ntp_indices.index(i)
            queued, = ev['META'][k]
            admitted, = ev['ROUTE'][k]
            ready, = ev['READY'][k]
            t3_out, t3, _, usage = ev['T3'][k]
            assert source < queued < admitted < t3_out < ready < hdr
            assert pkt.xmit_ts == t3 and usage == 0
            acc = pins[j][1]
            assert abs((acc-pkt.recv_ts)*1e9/Q - (sfd-source)) < 40
            error = round((t3-acc)*1e9/Q, 3)
            if guarded:
                assert abs(error) < 50, (case, token, i, error)
        elif guarded:
            assert not reserved
        net = ev['NET'][j][0]
        # NET confirms the SFD timestamp, and can precede the final wire nibble.
        assert sfd < ev['OK'][j][0] < net
        rows.append(dict(case=case, tx=j, token=token, rx=i or None, source_ns=source, queue_ns=queued,
                         admit_ns=admitted, t3_out_ns=t3_out, ready_ns=ready, header_ns=hdr,
                         grant_ns=grant, fcs_ns=fcs, commit_ns=commit, sfd_ns=sfd,
                         end_ns=tx[j][1], confirm_ns=net, latency_ns=sfd-source, t3_pin_ns=error))
    assert [r['rx'] for r in rows if r['rx']] == list(range(1, len(PLAN)+1))
    if guarded and case == 'poll':
        assert rows[1]['token'] == 'gw' and rows[1]['grant_ns'] == rows[0]['fcs_ns'] + 20
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--baseline', action='store_true')
    parser.add_argument('--phases', type=int, nargs='+', choices=(8, 21), default=(8, 21))
    args = parser.parse_args()
    writer = None
    for phase in args.phases:
        folder = args.work.resolve()/str(phase)
        bench.build(args.rtl.resolve(), folder, phase)
        for case in ('train', 'poll'):
            lines = simulate(folder, case)
            for row in inspect(lines, case, not args.baseline):
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, ['phase_ns', *row], lineterminator='\n')
                    writer.writeheader()
                writer.writerow(dict(phase_ns=phase, **row))
            sys.stdout.flush()


if __name__ == '__main__':
    main()
