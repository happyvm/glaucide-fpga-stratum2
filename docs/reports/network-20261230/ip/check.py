#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline packet corpus for the split MII IPv4/IPv6 admission filters."""
import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tx-latency-20261230/mix'))
from mix import TB, X, score, replay
from tools.golden import csum, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp

NONCE = 0x3255009000000000
PORT = 21000
HOSTS = replay.HOSTS
ID = 0x12345678


@dataclass(frozen=True)
class Case:
    name: str
    packet: bytes
    admission: str = 'drop'
    response: str = 'silent'
    closed: str = '-'
    role: str = 'probe'


def udp_ntp(ver, index, key=0, port=123):
    b = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+index).build()
    return udp.UdpDatagram(PORT+index, port, b+replay.signature(b, key)).build(*HOSTS[ver])


def v4(body, proto=17, **kw):
    return ipv4.IPv4Packet(*HOSTS[4], proto, body, ident=4567, **kw).build()


def v6(body, proto=17):
    return ipv6.IPv6Packet(*HOSTS[6], proto, body, hop_limit=17,
                           traffic_class=0xab, flow_label=0x12345).build()


def frag(body, flags=0, proto=17, reserved=0, ident=ID):
    return v6(struct.pack('>BBHI', proto, reserved, flags, ident)+body, 44)


def flip(packet, i):
    return packet[:i]+bytes([packet[i] ^ 1])+packet[i+1:]


def guard(ver, index, signed):
    payload = udp_ntp(ver, index, signed)
    return Case(f'guard_{index}', (v4 if ver == 4 else v6)(payload), 'udp',
                'cmac' if signed else 'ntp', role='guard')


def scenarios(icmp4_errors=False):
    # Keep one NTP guard before and after each probe, with no reset between
    # members of a batch. For fragment pairs the two guards bracket the group.
    def batch(ver, *groups):
        result = [guard(ver, 101, 0)]
        for idx, group in enumerate(groups, 1):
            result.extend(group if isinstance(group, list) else [group])
            result.append(guard(ver, 101+idx, int(idx == len(groups))))
        return result

    u = udp_ntp(4, 1)
    yield 'v4_flags', batch(4,
        Case('df_clear', v4(u, df=False), 'udp', 'ntp'),
        Case('mf', v4(u, df=False, mf=True)),
        Case('offset_one', v4(u, df=False, frag_offset=1)),
        Case('mf_offset_max', v4(u, df=False, mf=True, frag_offset=8191)),
        Case('df_mf', v4(u, mf=True)))
    first = Case('first', v4(u[:16], df=False, mf=True))
    last = Case('last', v4(u[16:], df=False, frag_offset=2))
    yield 'v4_parts', batch(4, [first, last], [last, first],
        Case('mf_options', v4(u, df=False, mf=True, options=b'\1'*4)),
        Case('closed_options', v4(udp_ntp(4, 2, port=124), options=b'\1'*4), 'udp',
             'port4' if icmp4_errors else 'silent'))
    # Exercise all ten legal lengths and the EOL transition.
    for low, high in ((6, 9), (9, 12), (12, 15), (15, 16)):
        yield f'v4_ihl{low}', batch(4, *[
            Case(f'ihl_{ihl}', v4(udp_ntp(4, ihl), options=b'\1'*(4*(ihl-5)-1)+b'\0'), 'udp', 'ntp')
            for ihl in range(low, high)])
    cross = bytes.fromhex('01 01 01 1e 03 ab 00 00')
    yield 'v4_options', batch(4,
        Case('tlv_cross_word', v4(udp_ntp(4, 1, 1), options=cross), 'udp', 'cmac'),
        Case('tlv_min', v4(udp_ntp(4, 2), options=bytes([30, 2, 1, 1])), 'udp', 'ntp'),
        Case('tlv_opaque_value', v4(udp_ntp(4, 3), options=bytes([30, 4, 131, 137])), 'udp', 'ntp'))
    yield 'v4_invalid', batch(4, *[
        Case(name, v4(u, options=bytes.fromhex(options)),
             response='parameter4' if icmp4_errors and name == 'length_zero' else 'silent')
        for name, options in [
            ('length_zero', '1e 00 00 00'), ('length_one', '1e 01 00 00'),
            ('length_missing', '01 01 01 1e'), ('overrun', '01 01 01 1e 06 bb 00 00'),
            ('after_eol', '00 01 00 00'), ('lsrr', '83 03 04 00'), ('ssrr', '89 03 04 00')]])
    echo4 = icmp.IcmpEcho(8, 123, 7, b'0123456789abcdef').build()
    yield 'v4_echo', batch(4,
        Case('bad_option_checksum', flip(v4(u, options=cross), 25)),
        Case('echo_options', v4(echo4, 1, options=cross), 'icmp', 'echo'),
        Case('echo_source_route', v4(echo4, 1, options=bytes([131, 3, 4, 0]))),
        Case('echo_mf', v4(echo4, 1, df=False, mf=True)),
        Case('echo_offset', v4(echo4, 1, df=False, frag_offset=1)))

    u = udp_ntp(6, 1)
    first, last = Case('first', frag(u[:16], 1)), Case('last', frag(u[16:], 16))
    yield 'v6_parts', batch(6, [first, last], [last, first],
        [first, Case('independent_atomic', frag(udp_ntp(6, 2)), 'atomic', 'ntp'), last])
    yield 'v6_flags', batch(6,
        Case('mf', frag(u, 1)), Case('offset_one', frag(u, 8)),
        Case('offset_max', frag(u, 0xfff8)), Case('mf_reserved', frag(u, 7, reserved=255)),
        Case('offset_reserved', frag(u, 14, reserved=255)))
    yield 'v6_atomic', batch(6,
        Case('id_zero', frag(u, ident=0), 'atomic', 'ntp'),
        Case('reserved', frag(udp_ntp(6, 2), 6, reserved=0xa5), 'atomic', 'ntp'),
        Case('signed', frag(udp_ntp(6, 3, 1), ident=0xffffffff), 'atomic', 'cmac'))
    a = frag(u)
    yield 'v6_truncated', batch(6,
        Case('short_fragment', a[:47]), Case('no_transport', a[:48]),
        Case('declared_eight', a[:4]+b'\x00\x08'+a[6:]),
        Case('short_udp', a[:52], 'atomic'), Case('bad_udp_checksum', flip(a, 54), 'atomic'),
        Case('no_next', frag(u, proto=59)))
    pad = bytes([17, 0, 1, 4, 0, 0, 0, 0])
    yield 'v6_extensions', batch(6, *[
        Case(name, v6(ext+u, proto)) for name, proto, ext in [
            ('hbh_padn', 0, pad), ('dest_padn', 60, pad),
            ('routing', 43, bytes([17])+bytes(7)), ('none', 59, b''),
            ('ah', 51, bytes([17, 1])+bytes(10)), ('esp', 50, bytes(8))]])
    yield 'v6_chains', batch(6,
        Case('hbh_dest', v6(bytes([60])+pad[1:]+pad+u, 0)),
        Case('hbh_atomic', v6(bytes([44])+pad[1:]+a[40:], 0)),
        Case('atomic_dest', frag(pad+u, proto=60)),
        Case('double_atomic', frag(a[40:], proto=44)),
        Case('truncated_hbh', v6(bytes([17, 9])+u, 0)))
    echo6 = icmpv6.Icmpv6Echo(128, 123, 7, b'0123456789abcdef').build(*HOSTS[6])
    yield 'v6_echo', batch(6,
        Case('direct', v6(echo6, 58), 'icmp', 'echo'),
        Case('atomic_icmp', frag(echo6, proto=58)),
        Case('fragment_icmp', frag(echo6, 1, 58)),
        Case('hbh_icmp', v6(bytes([58])+pad[1:]+echo6, 0)))

    def closed(size):
        data = bytes((n*37+n//256) & 255 for n in range(size))
        return udp.UdpDatagram(53535, 124, data).build(*HOSTS[6])

    message = closed(3)
    atom = frag(message, 6, reserved=0xa5)
    yield 'v6_closed', batch(6,
        Case('bad_checksum', flip(atom, 54), 'atomic', closed='bad'),
        Case('zero_checksum', atom[:54]+bytes(2)+atom[56:], 'atomic', closed='bad'),
        Case('first_closed', frag(closed(8), 1)),
        Case('hbh_closed', v6(pad+message, 0)),
        Case('quote_atomic', atom, 'atomic', 'port', 'sent'),
        Case('limited', v6(message), 'udp', closed='limited'))
    yield 'v6_quote', batch(6, Case('ordinary', v6(closed(0)), 'udp', 'port', 'sent'),
        Case('atomic_limited', atom, 'atomic', closed='limited'))
    yield 'v6_long', batch(6, Case('long_atomic', frag(closed(1444), 6, reserved=0xa5),
                                   'atomic', 'port', 'sent'))


def build(top, folder, extra_sources=()):
    folder.mkdir(parents=True, exist_ok=True)
    for name, source in [('watch.sv', X/'watch.sv'), ('leap.sv', replay.LEAP)]:
        (folder/name).write_text(source.read_text().replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-s', 'ip_watch', '-s', 'integrity_monitor', '-o', 'sim', top, *extra_sources, TB,
                    'leap.sv', 'watch.sv', HERE/'watch.sv', HERE.parent/'integrity/monitor.sv'],
                   cwd=folder, check=True, timeout=60)


def simulate(folder, batch, cases):
    with (folder/'mii.hex').open('w') as stream:
        stream.write('00\n'*1500)
        for case in cases:
            packet = case.packet
            kind = eth.ETHERTYPE_IPV6 if packet[0] >> 4 == 6 else eth.ETHERTYPE_IPV4
            replay.send(stream, kind, packet)
            stream.write('00\n' * (3100 if len(packet) > 1232 else 410))
    with (folder/f'{batch}.log').open('w') as stream:
        subprocess.run(['vvp', '-n', 'sim', '+li=0', '+ticks=3000000'], cwd=folder,
                       stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=90)


def transport(ev):
    """Check frames and completions, including the initial neighbour request."""
    tx = list(score._wire(ev['TX'], True))
    words = list(score._packets(ev['WORD'], True))
    assert tx and len(words) == len(tx)
    assert tx[0][2][:6] == eth.BROADCAST and tx[0][2][12:14] == b'\x08\x06'
    assert ev['FINAL'][0][1:] == (len(tx), len(tx), 0)
    for stage in 'COMMIT START LAST TAKE CAP OK RETIRE SEND LAUNCH ACCEPT NET ACK'.split():
        assert len(ev[stage]) == len(tx), stage
    boot, = ev['BOOT'][0]

    def third_sys(t):
        return t + 30 - ((t-boot) % 10)

    for i, (sfd, end, raw) in enumerate(tx):
        commit, slot, identity = ev['COMMIT'][i]
        assert words[i] == (commit, raw, False)
        assert i == slot and commit < ev['START'][i][0] < sfd
        assert ev['TAKE'][i] == (sfd,)
        cap, now, fast, stamp = ev['CAP'][i]
        assert cap == third_sys(sfd) and now == fast and stamp == now-86
        ok, win = ev['OK'][i]
        assert cap < ok < end and ok == ev['LAST'][i][0]+640 and win == 15
        assert ev['RETIRE'][i] == (third_sys(ok), i, identity, stamp)
        for stage in 'SEND LAUNCH ACCEPT NET ACK'.split():
            assert ev[stage][i][1] == (identity << 64) | stamp
    return tx


def reply(case, ver, frame, identity, stamp):
    """Decode an actual response and compare its content to the invoking bytes."""
    header = eth.EthFrame.parse(frame[:-4])
    assert (header.src, header.dst) == (replay.BOARD, replay.CLIENT)
    assert header.ethertype == (eth.ETHERTYPE_IPV4 if ver == 4 else eth.ETHERTYPE_IPV6)
    parser = ipv4.IPv4Packet if ver == 4 else ipv6.IPv6Packet
    ip = parser.parse(header.payload)
    assert (ip.dst, ip.src) == HOSTS[ver]
    proto = ip.proto if ver == 4 else ip.next_header
    data = ip.payload
    if proto == 17:
        assert data[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, data)
        packet = ntp.NtpPacket.parse(segment.payload)
        start = (case.packet[0] & 15)*4 if ver == 4 else (48 if case.admission == 'atomic' else 40)
        query = udp.UdpDatagram.parse(*HOSTS[ver], case.packet[start:])
        request = ntp.NtpPacket.parse(query.payload)
        assert (segment.sport, segment.dport) == (123, query.sport)
        assert packet.orig_ts == request.xmit_ts == NONCE+query.sport-PORT
        assert (packet.mode, packet.vn, packet.li, packet.stratum) == (4, 4, 0, 2)
        assert packet.extensions == replay.signature(segment.payload[:48], int(bool(request.extensions)))
        assert packet.recv_ts and abs(packet.xmit_ts-stamp) <= 429
        assert score._ntp(frame).identity() == (0, identity >> 64, identity & score.MASK)
        return ('cmac' if packet.extensions else 'ntp'), 0
    assert identity == 0
    if ver == 4:
        assert proto == 1 and not ip.options
        if case.response in ('port4', 'parameter4'):
            # Both batches start with a fresh error slot. Later malformed
            # options in the same batch must still be silent.
            kind = (3, 3, 0) if case.response == 'port4' else (12, 0, 21)
            assert (data[0], data[1], data[4]) == kind and data[5:8] == bytes(3)
            assert csum.internet_checksum(data) == 0
            length = 4*(case.packet[0] & 15) + 8
            assert data[8:] == case.packet[:length]
            return case.response, length
        assert icmp.IcmpEcho.parse(data) == icmp.IcmpEcho(0, 123, 7, b'0123456789abcdef')
        return 'echo', 0
    assert proto == 58
    assert csum.upper_layer_ok(csum.pseudo_header_v6(ip.src, ip.dst, proto, len(data)), data)
    if data[0] == 129:
        echo = icmpv6.Icmpv6Echo.parse(ip.src, ip.dst, data)
        assert echo == icmpv6.Icmpv6Echo(129, 123, 7, b'0123456789abcdef')
        return 'echo', 0
    assert data[:2] == bytes([1, 4]) and data[4:8] == bytes(4)
    assert data[8:] == case.packet[:1232] and len(header.payload) == 40+len(data)
    return 'port', len(data)-8


def inspect(batch, cases, ev):
    rx = list(score._wire(ev['RX'], False))
    tx = transport(ev)
    assert len(rx) == len(ev['IP']) == len(cases)
    assert not ev['CANCEL']
    assert len(ev['DEC']) == len(ev['T3']) == sum(c.response in ('ntp', 'cmac') for c in cases)
    assert len(ev['CLOSED']) == sum(c.closed != '-' for c in cases)
    assert len(ev['VERIFY']) == sum(c.closed in ('bad', 'sent') for c in cases)
    assert len(ev['ERROR6']) == sum(c.closed == 'sent' for c in cases)
    assert tx[0][1] < rx[0][0]
    assert cases[0].role == cases[-1].role == 'guard'
    assert all(t < rx[0][0] for t, in ev['EPOCH'])
    serial = 1
    for i, (case, (t, end, raw), ip) in enumerate(zip(cases, rx, ev['IP'], strict=True)):
        limit = rx[i+1][0] if i+1 < len(rx) else ev['FINAL'][0][0]
        packet = case.packet
        ver = packet[0] >> 4
        kind = eth.ETHERTYPE_IPV6 if ver == 6 else eth.ETHERTYPE_IPV4
        assert raw[:-4] == eth.EthFrame(replay.BOARD, replay.CLIENT, kind, packet).build(pad=True)
        admission_time, family, proto, length, flags, fragment = ip
        assert family == ver and t < admission_time < limit
        assert proto == packet[6 if ver == 6 else 9]
        actual = {0: 'drop', 1: 'udp', 2: 'icmp', 5: 'atomic'}[flags]
        assert actual == case.admission, (batch, case.name, actual, case.admission)
        if ver == 4:
            assert length == int.from_bytes(packet[2:4], 'big')-4*(packet[0] & 15)
        else:
            assert length == int.from_bytes(packet[4:6], 'big')-8*(actual == 'atomic')
        if actual == 'atomic':
            assert fragment == (packet[41] << 34) | ((packet[43] >> 1 & 3) << 32) | int.from_bytes(packet[44:48], 'big')
        else:
            assert fragment == 0
        # The closed-port block is observed before and after checksum validation.
        def events(name):
            return [r[1:] for r in ev[name] if t < r[0] < limit]

        cooldown = ''
        if case.closed != '-':
            (port, capture, cooldown), = events('CLOSED')
            assert port == 124 and capture == int(case.closed != 'limited')
            assert (cooldown > 0) == (case.closed == 'limited')
        else:
            assert not events('CLOSED')
        assert events('VERIFY') == ([(int(case.closed == 'sent'),)] if case.closed in ('bad', 'sent') else [])
        assert events('ERROR6') == ([()] if case.closed == 'sent' else [])
        result, quote, latency = 'silent', 0, ''
        assert len(events('DEC')) == len(events('T3')) == int(case.response in ('ntp', 'cmac'))
        if serial < len(tx) and tx[serial][0] < limit:
            sfd, _, wire = tx[serial]
            assert end <= sfd
            result, quote = reply(case, ver, wire, ev['COMMIT'][serial][2], ev['CAP'][serial][-1])
            latency = sfd-t
            serial += 1
        assert result == case.response, (batch, case.name, result, case.response)
        yield (batch, i+1, case.role, case.name, ver, len(packet), proto, case.admission, actual,
               case.response, result, case.closed, cooldown, quote, latency)
    assert serial == len(tx), 'unexpected frame'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--icmp4-errors', action='store_true', help='split R02 IPv4 error transmitter')
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--recheck', action='store_true', help='inspect existing logs only')
    args = parser.parse_args()
    folder = args.work.resolve()
    if not args.recheck:
        build(args.rtl.resolve(), folder)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(('batch index role name family ip_bytes outer_protocol expected_ip observed_ip '
                     'expected_tx observed_tx error_path cooldown_net quote_bytes rx_tx_sfd_ns').split())
    for batch, cases in scenarios(args.icmp4_errors):
        if not args.recheck:
            simulate(folder, batch, cases)
        ev = score._events((folder/f'{batch}.log').read_text().splitlines())
        writer.writerows(inspect(batch, cases, ev))
        sys.stdout.flush()


if __name__ == '__main__':
    main()
