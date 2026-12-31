#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline RX integrity and recovery tests on the generated MII top."""
import argparse
import csv
from dataclasses import dataclass
from pathlib import Path
import struct
import subprocess
import sys
import zlib

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE.parents[3]), str(HERE.parents[1] / 'xleave-20261230')]
import replay
from tools.golden import arp, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_arty_channels import BOARD, CLIENT, PREAMBLE, TB

ORIGIN = 0x517AB30000000000
TYPES = ('n4', 's4', 'n6', 's6', 'e4', 'e6', 'arp', 'nd')
# FCS covers every bit position for every class. A good frame follows each
# set of four. Keep the eight valid NTP requests within the per-source quota.
CASES = {f'fcs_{kind}': (kind, 'fcs', 32) for kind in TYPES}
CASES.update({f'udp_{kind}': (kind, 'udp', 16) for kind in TYPES[:4]})
CASES.update({f'icmp_{kind}': (kind, 'icmp', 16) for kind in ('e4', 'e6', 'nd')})
CASES.update({f'ip_{kind}': (kind, 'ip', 16) for kind in ('n4', 's4', 'e4')})
CASES.update({f'zero_{kind}': (kind, 'zero', 4) for kind in TYPES[:4]})
CASES.update({f'phy_{kind}': (kind, 'phy', 4) for kind in TYPES})


def valid_sum(*parts):
    data = b''.join(parts)
    if len(data) % 2:
        data += b'\x00'
    total = sum(struct.unpack(f'>{len(data)//2}H', data))
    return total > 0 and total % 65535 == 0


def pseudo(src, dst, proto, size):
    if len(src) == 4:
        return src + dst + struct.pack('>HH', proto, size)
    return src + dst + struct.pack('>II', size, proto)


def fcs(data):
    return zlib.crc32(data).to_bytes(4, 'little')


def flip(data, offset, bit):
    i = offset + bit // 8
    return data[:i] + bytes([data[i] ^ (1 << (bit % 8))]) + data[i+1:]


@dataclass(frozen=True)
class Request:
    wire: bytes
    error_nibble: int | None
    kind: str
    fault: str
    ident: int
    src: bytes
    dst: bytes
    sport: int
    key: int
    reply: bytes

    @property
    def accepted(self):
        return self.fault in ('clean', 'encoded', 'absent4')

    @property
    def terminal_error(self):
        return self.fault in ('fcs', 'phy')


def make(kind, fault, bit, ident):
    family = 6 if kind in ('nd', 'e6', 'n6', 's6') else 4
    src, dst = replay.HOSTS[family]
    sport, key, reply = 0, 0, b''
    mac = BOARD
    if kind == 'arp':
        src = src[:-1] + bytes([100 + ident])
        msg = arp.ArpPacket(arp.OP_REQUEST, CLIENT, src, bytes(6), dst).build()
        reply = arp.ArpPacket(arp.OP_REPLY, BOARD, dst, CLIENT, src).build()
        frame = eth.EthFrame(eth.BROADCAST, CLIENT, eth.ETHERTYPE_ARP, msg).build(pad=True)
    else:
        target = dst
        if kind == 'nd':
            src = src[:-1] + bytes([100 + ident])
            target = ipv6.solicited_node(dst)
            mac = ipv6.multicast_mac(target)
            proto = 58
            msg = icmpv6.NeighborSolicitation(dst, [(icmpv6.OPT_SLLA, CLIENT)]).build(src, target)
            reply = icmpv6.NeighborAdvertisement(dst, options=[(icmpv6.OPT_TLLA, BOARD)]).build(dst, src)
        elif kind.startswith('e'):
            # All four byte enables. Include long echoes so that the TX
            # path starts before the input checksum is known.
            size = (24 if not 12 <= bit < 16 else (1472 if family == 4 else 1452)) - bit % 4
            data = bytes((i + ident) % 251 for i in range(size))
            if family == 4:
                proto = 1
                msg = icmp.IcmpEcho(8, 456, ident, data).build()
                reply = icmp.IcmpEcho(0, 456, ident, data).build()
            else:
                proto = 58
                msg = icmpv6.Icmpv6Echo(128, 456, ident, data).build(src, dst)
                reply = icmpv6.Icmpv6Echo(129, 456, ident, data).build(dst, src)
        else:
            proto = 17
            key = (1 if ident % 2 else 1024) if kind.startswith('s') else 0
            body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=ORIGIN + ident).build()
            body += replay.signature(body, key)
            sport = 23000 + ident
            if fault == 'encoded':
                no_port = udp.UdpDatagram(0, 123, body).build(src, dst)
                sport = int.from_bytes(no_port[6:8], 'big')
            msg = udp.UdpDatagram(sport, 123, body).build(src, dst)
            if fault == 'encoded':
                assert msg[6:8] == b'\xff\xff' and sport != 0
            if fault.startswith('absent'):
                msg = msg[:6] + bytes(2) + msg[8:]
        if fault in ('icmp', 'udp'):
            msg = flip(msg, 6 if fault == 'udp' else 2, bit)
        if proto == 17:
            assert (msg[6:8] == bytes(2)) == fault.startswith('absent')
        hdr = b'' if proto == 1 else pseudo(src, target, proto, len(msg))
        assert valid_sum(hdr, msg) == (fault not in ('icmp', 'udp', 'absent4', 'absent6'))
        if family == 4:
            ip = ipv4.IPv4Packet(src, dst, proto, msg).build()
            if fault == 'ip':
                ip = flip(ip, 10, bit)
            assert valid_sum(ip[:20]) == (fault != 'ip')
            etype = eth.ETHERTYPE_IPV4
        else:
            ip = ipv6.IPv6Packet(src, target, proto, msg, hop_limit=255 if kind == 'nd' else 64).build()
            etype = eth.ETHERTYPE_IPV6
        frame = eth.EthFrame(mac, CLIENT, etype, ip).build(pad=True)
    wire = frame + fcs(frame)
    if fault == 'fcs':
        wire = flip(wire, len(frame), bit)
    assert 64 <= len(wire) <= 1518
    assert (fcs(frame) == wire[-4:]) == (fault != 'fcs')
    err = (0, 27, len(frame)*2, len(wire)*2-1)[bit] if fault == 'phy' else None
    return Request(wire, err, kind, fault, ident, src, dst, sport, key, reply)


def plan(case):
    kind, fault, count = CASES[case]
    requests = []
    for bit in range(count):
        mode = fault
        if mode == 'zero':
            mode = 'encoded' if bit % 2 else 'absent' + kind[-1]
        requests.append(make(kind, mode, bit, len(requests) + 1))
        if bit % 4 == 3 or fault in ('zero', 'phy'):
            requests.append(make(kind, 'clean', bit, len(requests) + 1))
    return requests


def write_input(path, requests):
    with path.open('w') as stream:
        stream.write('00\n' * 1500)
        for req in requests:
            for i, byte in enumerate(PREAMBLE + req.wire):
                for sub in range(2):
                    symbol = 16 | ((byte >> (4*sub)) & 15)
                    if 2*(i-len(PREAMBLE)) + sub == req.error_nibble:
                        symbol |= 32
                    stream.write(f'{symbol:02x}\n')
            stream.write('00\n' * 24)
        stream.write('00\n' * 4000)


def build(top, folder, phase):
    source = TB.read_text()
    for before, after in [
            ('#8; forever #20 tx', f'#{phase}; forever #20 tx'),
            ('reg [4:0] symbol', 'reg [5:0] symbol'),
            (".rx_er(1'b0)", ".rx_er(symbol[5])")]:
        assert source.count(before) == 1, before
        source = source.replace(before, after)
    (folder / 'tb.sv').write_text(source)
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe',
                    '-s', 'integrity_monitor', '-o', 'sim', top, 'tb.sv',
                    replay.LEAP, HERE / 'monitor.sv'], cwd=folder, check=True, timeout=60)


def simulate(folder, case, requests):
    run = folder / case
    run.mkdir(exist_ok=True)
    write_input(run / 'mii.hex', requests)
    with (run / 'run.log').open('w') as stream:
        subprocess.run(['vvp', folder / 'sim', '+li=0', '+ticks=3000000'], cwd=run,
                       stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=180)


def frames(lines):
    last = -1
    packets = []
    for line in lines:
        if not line.startswith('TX '):
            continue
        _, t, value = line.split()
        t = int(t)
        if t != last + 1:
            assert not packets or t - last >= 25, 'short IFG'
            packets.append([])
        packets[-1].append(int(value, 16))
        last = t
    for symbols in packets:
        wire = bytes(a + (b << 4) for a, b in zip(symbols[::2], symbols[1::2], strict=True))
        assert wire.startswith(PREAMBLE)
        data = wire[len(PREAMBLE):]
        assert 64 <= len(data) <= 1518
        assert data[-4:] == fcs(data[:-4]), 'TX FCS'
        yield eth.EthFrame.parse(data[:-4])


def check_input(lines, requests):
    stamps, ends, data = [], [], bytearray()
    for line in lines:
        if line.startswith('STAMP '):
            assert not data and len(stamps) == len(ends)
            stamp = int(line.split()[1], 16)
            assert stamp >> 64 == 1
            stamps.append(stamp & ((1 << 64) - 1))
        if line.startswith('WORD '):
            assert len(stamps) == len(ends)+1
            word = int(line.split()[1], 16)
            keep, last, error = (word >> 2) & 15, bool(word & 2), bool(word & 1)
            assert keep in (8, 12, 14, 15) and (last or (keep == 15 and not error))
            data.extend((word >> 6).to_bytes(4, 'big')[:keep.bit_count()])
            if last:
                ends.append((bytes(data), error))
                data.clear()
    assert not data and len(stamps) == len(ends) == len(requests)
    elapsed = 0
    for req, result, stamp in zip(requests, ends, stamps, strict=True):
        assert result == (req.wire[:-4], req.terminal_error), (req.ident, req.fault)
        # 40 ns per MII symbol. Permit one unit of NTP fractional rounding.
        assert abs((stamp-stamps[0])*10**9 - elapsed*(1 << 32)) <= 10**9
        elapsed += 40*(2*(len(PREAMBLE) + len(req.wire)) + 24)
    return stamps


def check_response(req, stamp, frame):
    assert (frame.src, frame.dst) == (BOARD, CLIENT)
    raw = frame.payload
    if req.kind == 'arp':
        assert frame.ethertype == eth.ETHERTYPE_ARP
        assert raw == req.reply + bytes(18)
        return
    if len(req.src) == 4:
        assert frame.ethertype == eth.ETHERTYPE_IPV4 and raw[0] == 0x45
        assert valid_sum(raw[:20]) and int.from_bytes(raw[2:4], 'big') == len(raw)
        ip = ipv4.IPv4Packet.parse(raw)
        proto = ip.proto
    else:
        assert frame.ethertype == eth.ETHERTYPE_IPV6
        assert 40 + int.from_bytes(raw[4:6], 'big') == len(raw)
        ip = ipv6.IPv6Packet.parse(raw)
        proto = ip.next_header
        if req.kind == 'nd':
            assert ip.hop_limit == 255
    assert (ip.src, ip.dst) == (req.dst, req.src)
    hdr = b'' if proto == 1 else pseudo(ip.src, ip.dst, proto, len(ip.payload))
    assert valid_sum(hdr, ip.payload)
    if req.reply:
        assert proto == (1 if len(req.src) == 4 else 58)
        assert ip.payload == req.reply
        return
    assert proto == 17 and ip.payload[6:8] != bytes(2)
    d = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    assert (d.sport, d.dport) == (123, req.sport)
    packet = ntp.NtpPacket.parse(d.payload)
    assert (packet.mode, packet.vn, packet.li, packet.stratum) == (4, 4, 0, 2)
    assert packet.orig_ts == ORIGIN + req.ident and packet.recv_ts == stamp and packet.xmit_ts
    assert packet.extensions == replay.signature(d.payload[:48], req.key)


def verify(lines, requests, phase, order=None):
    assert not any('FATAL' in s or 'ERROR:' in s or s.endswith((' step', ' unsync')) for s in lines)
    stamps = check_input(lines, requests)
    boot, *responses = frames(lines)
    # The internal SFD strobe occurs one TX period before the last
    # preamble nibble reaches the pins. Both have the same phase.
    sfd = [int(s.split()[1]) for s in lines if s.startswith('EV ') and s.endswith(' tx_sfd')]
    assert len(sfd) == 1 + len(responses)
    assert all(t % 40 == (phase + 20) % 40 for t in sfd), 'wrong TX phase'
    local = replay.HOSTS[4][1]
    gateway = local[:3] + bytes([1])
    arp0 = arp.ArpPacket(arp.OP_REQUEST, BOARD, local, bytes(6), gateway)
    assert boot == eth.EthFrame(eth.BROADCAST, BOARD, eth.ETHERTYPE_ARP, arp0.build() + bytes(18))
    expected = [(req, s) for req, s in zip(requests, stamps, strict=True) if req.accepted]
    assert len(expected) == len(responses), ('expected vs received', len(expected), len(responses))
    if order is not None:
        lookup = {req.ident: (req, stamp) for req, stamp in expected}
        assert sorted(order) == sorted(lookup)
        expected = [lookup[i] for i in order]
    for (req, stamp), frame in zip(expected, responses, strict=True):
        check_response(req, stamp, frame)
    served = [(int(line.split()[1], 16), int(line.split()[2], 16))
              for line in lines if line.startswith('SERVE ')]
    assert served == [(ORIGIN + r.ident, 0) for r in requests if r.accepted and not r.reply]
    idle, = [line.split()[1:] for line in lines if line.startswith('IDLE ')]
    assert [int(x, 16) for x in idle] == [16, 0, 0, 0, 0, 0, 0], idle
    count, = [line.split()[1:] for line in lines if line.startswith('COUNT ')]
    debit, issue, credit, grants, ends, rewinds, commits, acks = map(int, count)
    assert len(requests) == debit == issue == credit
    assert grants == ends == commits + rewinds
    assert commits == acks == len(expected)+1
    return (len(requests), sum(r.terminal_error for r in requests),
            len(requests)-len(expected), len(responses), credit, grants, rewinds, commits)


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('top', type=Path)
    arg.add_argument('work', type=Path)
    arg.add_argument('--phase', type=int, default=8, choices=range(40))
    arg.add_argument('--cases', choices=list(CASES), nargs='+', default=list(CASES))
    arg.add_argument('--recheck', action='store_true')
    args = arg.parse_args()
    folder = args.work.resolve()
    folder.mkdir(parents=True, exist_ok=True)
    if not args.recheck:
        build(args.top.resolve(), folder, args.phase)
    output = csv.writer(sys.stdout, lineterminator='\n')
    output.writerow('phase_ns case rx terminal_err rejected replies rx_credits tx_grants rewinds commits'.split())
    for case in args.cases:
        requests = plan(case)
        if not args.recheck:
            simulate(folder, case, requests)
        lines = (folder / case / 'run.log').read_text().splitlines()
        try:
            row = verify(lines, requests, args.phase)
        except Exception as exc:
            raise RuntimeError(case) from exc
        output.writerow([args.phase, case, *row])
        sys.stdout.flush()


if __name__ == '__main__':
    main()
