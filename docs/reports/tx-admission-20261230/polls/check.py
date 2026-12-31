#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all signed-poll bytes, confirmations and measured admission windows."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import sys
import types

import run
from run import BOARD, CLIENT, LOCAL, NONCE, PEER, PORT, ROUTER, arp, collision, eth, icmpv6, ipv6, ntp, replay, udp
from tools.mixed.check_server_cmac import mac

# As in tx-launch-20261230/prepare.py, take the registered D on the pins
# and expect capture of the launch toggle with 20 ns compensation.
text = (collision.X/'score.py').read_text()
text = run.unique(text, 'take == sfd + 40', 'take == sfd')
text = run.unique(text, '(acc - 258)', '(acc - 86)')
score = types.ModuleType('launch_score')
sys.modules[score.__name__] = score
exec(compile(text, str(collision.X/'score.py'), 'exec'), score.__dict__)


def neighbor(version, tx, rx):
    if version == 4:
        local = replay.HOSTS[4][1]
        request = arp.ArpPacket(arp.OP_REQUEST, BOARD, local, bytes(6), ROUTER)
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, local)
        assert tx == eth.EthFrame(b'\xff'*6, BOARD, eth.ETHERTYPE_ARP, request.build()).build(pad=True)
        assert rx == eth.EthFrame(BOARD, CLIENT, eth.ETHERTYPE_ARP, reply.build()).build(pad=True)
        return collision.UP
    group = ipv6.solicited_node(PEER)
    ns = icmpv6.NeighborSolicitation(PEER, [(icmpv6.OPT_SLLA, BOARD)])
    packet = ipv6.IPv6Packet(LOCAL, group, 58, ns.build(LOCAL, group), hop_limit=255)
    assert tx == eth.EthFrame(ipv6.multicast_mac(group), BOARD, eth.ETHERTYPE_IPV6, packet.build()).build()
    assert rx == eth.EthFrame(BOARD, CLIENT, eth.ETHERTYPE_IPV6, run.advertisement()).build()
    return PEER


def cy(ns):
    assert ns % 20 == 0
    return ns//20


def identify(lines, case, ev, trace):
    stats = score.verify(lines)
    n = 1+bool(case.second)
    assert stats['client'] == 1 and stats['server'] == stats['saves'] == n
    assert stats['control'] == 1+case.echo and not stats['hits'] and not stats['rewinds']
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    pins = list(score._wire(ev['TX'], True))
    rx = list(score._wire(ev['RX'], False))
    assert len(rx) == n+1+case.echo and len(pins) == len(rx)+1
    assert [score._ntp(frame) is not None for _, _, frame in rx] == [False]*(1+case.echo)+[True]*n
    if case.second:
        assert rx[-1][0]-rx[-2][0] == 12320+case.gap*40
    symbols = [(int(t), int(v, 16)) for _, t, v in
               (line.split() for line in lines if line.startswith('TX '))]
    frames = list(collision.unicast(symbols))
    assert len(frames) == len(pins)-1
    peer = neighbor(case.upstream, pins[0][2][:-4], rx[0][2][:-4])
    assert [x[1] for x in trace['LOOK']] == ['0', '1']
    (anchor, initial), = trace['TIME']
    anchor, initial = int(anchor), int(initial, 16)
    assert pins[0][1] < rx[0][0] < rx[0][1] < anchor < rx[1][0]

    def error(value, sfd):
        return ((value << 32)-initial)*1e9/(1<<64) - (sfd-anchor)

    (confirm, bundle), = trace['CONFIRM']
    (_, ram_t1, ram_nonce, pending), = trace['END']
    assert int(pending, 16) == 0
    for (time, size), (_, _, frame), (commit, *_) in zip(trace['BODY'], pins, ev['COMMIT'], strict=True):
        assert len(frame) == int(size)+4 and int(time) < commit

    # Decode the request nonce and port rather than assuming any ordering
    # between client and server egress. This also handles a reordered poll.
    replies = []
    poll, echo = None, False
    for i, (version, ip) in enumerate(frames, 1):
        sfd = pins[i][0]
        stamp = ev['CAP'][i][-1]
        assert abs(error(stamp, sfd)) < 15
        if version == 6 and ip.next_header == 58:
            assert case.echo and i == 1 and not echo and (ip.dst, ip.src) == replay.HOSTS[6]
            assert ip.payload == icmpv6.Icmpv6Echo(129, 123, 1, bytes(1452)).build(ip.src, ip.dst)
            echo = True
            continue
        assert (ip.proto if version == 4 else ip.next_header) == 17 and ip.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        pkt = ntp.NtpPacket.parse(segment.payload)
        if pkt.mode == 3:
            assert poll is None and (version, ip.src, ip.dst) == (case.upstream, replay.HOSTS[case.upstream][1], peer)
            assert segment.sport >= 49152 and segment.dport == 123
            header = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=pkt.xmit_ts).build()
            assert segment.payload == header+(1).to_bytes(4, 'big')+mac(header, 1)
            assert pkt.xmit_ts == int(ram_nonce, 16) != 0 and int(ram_t1, 16) == stamp != 0
            assert int(bundle, 16) == (pkt.xmit_ts << 64) | stamp
            assert int(confirm) == ev['NET'][i][0]
            poll = i
            t1 = error(stamp, sfd)
        else:
            j = len(replies)
            mode = (case.first, case.second)[j]
            assert version == int(mode[1]) and (ip.dst, ip.src) == replay.HOSTS[version]
            assert (segment.sport, segment.dport) == (123, PORT+j)
            assert (pkt.mode, pkt.vn, pkt.li, pkt.stratum) == (4, 4, 0, 2)
            assert pkt.orig_ts == NONCE+j and pkt.recv_ts != 0
            assert pkt.extensions == replay.signature(segment.payload[:48], int(mode[0]=='s'))
            rxsfd = rx[-n+j][0]
            t2 = error(pkt.recv_ts, rxsfd)
            t3 = (pkt.xmit_ts-stamp)*1e9/(1<<32)
            pin = error(pkt.xmit_ts, sfd)
            assert abs(t2) < 40 and abs(t3) <= 100 and abs(pin) <= 100
            replies.append((i, mode, rxsfd, sfd, round(t2, 3), round(t3, 3), round(pin, 3)))
    assert poll and echo == case.echo and len(replies) == n
    return poll, pins[poll][0], int(confirm), round(t1, 3), ram_t1, replies


def inspect(case, lines, legacy):
    ev = score._events(lines)
    trace = defaultdict(list)
    for line in lines:
        if line.startswith('COL '):
            _, name, *values = line.split()
            trace[name].append(values)
    poll, poll_sfd, confirm, t1, ram_t1, replies = identify(lines, case, ev, trace)
    (offer,), = trace['OFFER']
    (record,) = trace['POLL']
    grant, reserved, budget, busy = map(int, record)
    assert grant >= int(offer) and not reserved and budget == 192
    take, = [int(t) for t, port in trace['UDP'] if port == '123']
    assert grant < take
    fcs, size = map(int, trace['BODY'][poll])
    assert size == (110 if case.upstream == 4 else 130)
    assert take < fcs < poll_sfd < confirm
    cycles = cy(fcs-grant)
    if busy:
        end = next(int(t) for t, in trace['LAST'] if int(t) >= grant)
        assert take == end+20
    else:
        assert take == grant+20
    if legacy:
        expected_busy = case.upstream == 6 and case.scenario in ('overtake', 'follow')
        assert busy == expected_busy
        assert cycles == (197 if busy else 178 if case.upstream == 4 else 183)
        assert take-grant == (300 if busy else 20)
        if busy:
            assert end == grant+280
    assert len(trace['HOLD']) == 2*len(replies)
    assert len(trace['REPLY']) == len(trace['META']) == len(trace['FREEZE']) == len(replies)
    assert len(ev['T3']) == len(ev['DEC']) == len(replies)
    for j, (index, mode, rx, sfd, t2, t3, pin) in enumerate(replies):
        meta, ahead, setup = map(int, trace['META'][j])
        decision = ev['DEC'][j][0]
        reply_grant = int(trace['REPLY'][j][0])
        freeze, queued, protected = map(int, trace['FREEZE'][j])
        assert freeze == ev['T3'][j][0]
        prediction = freeze-20
        begin, active = map(int, trace['HOLD'][2*j])
        release, inactive = map(int, trace['HOLD'][2*j+1])
        reply_fcs = int(trace['BODY'][index][0])
        assert active and not inactive and not begin <= grant < release
        assert meta < reply_grant < reply_fcs
        assert rx < decision < meta <= prediction < reply_fcs < sfd
        assert protected and begin <= freeze < release
        assert setup == (160 if mode[0]=='s' else 24)
        assert ahead == (max(0, budget-cy(meta-grant)) if grant <= meta else 0)
        assert cy(prediction-meta) == ahead+9
        if legacy:
            assert begin == meta+20 and release == begin+20*(ahead+setup)
            if case.scenario != 'follow':
                assert (meta == grant) == (case.scenario == 'edge')
        else:
            assert trace['OUTSTANDING'] == [['0']]
            assert reply_grant == meta+20 and cycles <= budget
            assert len(trace['WANT']) == len(replies)
            want = int(trace['WANT'][j][0])
            assert want <= meta and begin == want+20 and grant != meta
            assert release == reply_fcs+20 and 0 < cy(reply_fcs-meta) <= 352
            assert (grant < meta) == (poll < index)
            if grant < meta:
                assert fcs < meta
        # A poll appearing before a reply on MII must have reached the FCS
        # accounting point by the T3 prediction edge, including equality.
        margin = cy(prediction-fcs) if poll < index else ''
        if margin != '':
            assert margin >= 0
        drain = cy(meta+20-begin)
        hold = cy(release-meta)-1
        assert drain >= 0 and 0 < hold <= 352 and drain+hold == cy(release-begin)
        yield [case.name, case.upstream, case.phase, case.scenario, case.echo, case.gap, j+1, mode,
               cy(grant-int(offer)), cy(take-grant), busy, cycles, budget-cycles,
               poll_sfd-int(offer), confirm-int(offer), t1, cy(grant-meta), cy(meta-decision), cy(reply_grant-meta), ahead,
               cy(prediction-meta), cy(release-begin), drain, hold, cy(release-reply_fcs),
               int(poll < index), margin, queued, sfd-rx, t2, t3, pin, rx, int(offer), ram_t1, f'{ev["T3"][j][1]:016x}']


HEADER = ('case upstream phase scenario echo extra_nibbles reply mode offer_grant grant_take busy '
          'poll_fcs budget_margin offer_sfd_ns offer_confirm_ns t1_pin_ns grant_vs_meta decision_meta meta_grant_reply '
          'ahead meta_predict reserve drain hold release_vs_fcs poll_first fcs_margin queued '
          'latency_ns t2_pin_ns t3_confirm_ns t3_pin_ns rx_sfd_ns offer_ns ram_t1_hex t3_hex').split()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--legacy', action='store_true', help='check the v6 fixed reservation')
    args = parser.parse_args()
    if not __debug__:
        parser.error('enable Python assertions')
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(HEADER)
    for case in run.cases():
        lines = (args.work/case.name/'trace.log').read_text().splitlines()
        for row in inspect(case, lines, args.legacy):
            writer.writerow(row)


if __name__ == '__main__':
    main()
