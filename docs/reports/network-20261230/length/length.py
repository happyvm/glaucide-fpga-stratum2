#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay IPv4, IPv6 and UDP length cases at the simulated MII pins."""
import argparse
from collections import defaultdict
import csv
from dataclasses import dataclass
import hashlib
from pathlib import Path
import struct
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.dont_write_bytecode = True
sys.path.insert(0, str(HERE.parents[1] / 'xleave-20261230'))
sys.path.insert(0, str(HERE.parents[3]))
import replay
from replay import BOARD, CLIENT, HOSTS, TB, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.golden import csum
from tools.mixed.check_arty_channels import PREAMBLE, unicast


def u16(n):
    return n.to_bytes(2, 'big')


def pattern(length):
    return bytes((x % 251) + 1 for x in range(length))


@dataclass
class Case:
    name: str
    family: int
    index: int
    src: bytes
    dst: bytes
    raw: bytes
    declared: int       # total length IPv4, payload length IPv6
    udp_len: int | None
    response: str
    echo_reply: bytes
    gap: int

    @property
    def size(self):
        return 20 if self.family == 4 else 40

    @property
    def ip_body(self):
        return self.declared - (20 if self.family == 4 else 0)


def nonce(n):
    return 0x1234567800000000 + n


def cases(family):
    plan = []
    size = 20 if family == 4 else 40
    mtu = 1500-size
    src0, dst = HOSTS[family]
    pseudo = csum.pseudo_header_v4 if family == 4 else csum.pseudo_header_v6

    def add(name, response='none', *, n=48, ip=None, ulen=None, cut=0,
            extra=0, signed=False, echo=False, no_pad=False, raw_limit=None, gap=None):
        index = len(plan)+1
        src = src0[:-1] + bytes([20+index])
        answer = b''
        if echo:
            assert n >= 8
            payload = pattern(n-8)
            if family == 4:
                proto = 1
                seg = icmp.IcmpEcho(8, 31415, index, payload).build()
                answer = icmp.IcmpEcho(0, 31415, index, payload).build()
            else:
                proto = 58
                seg = icmpv6.Icmpv6Echo(128, 31415, index, payload).build(src,dst)
                answer = icmpv6.Icmpv6Echo(129, 31415, index, payload).build(dst,src)
        else:
            proto = 17
            body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=nonce(index)).build()
            if signed:
                ext = n-68
                if ext:
                    assert ext >= 16 and ext % 4 == 0
                    body += struct.pack('>HH', 0xf501, ext)+pattern(ext-4)
                body += replay.signature(body, 1)
            else:
                body = body[:n]+pattern(max(0,n-48))
            assert len(body) == n
            if ulen is None:
                ulen = n+8
            zero = struct.pack('>HHHH', 24000+index, 123, ulen, 0) + body
            # Keep the checksum valid over the actual IP payload when only
            # the UDP length field is changed.
            ph = pseudo(src,dst,17,len(zero))
            seg = zero[:6]+u16(csum.upper_layer_checksum(ph,zero) or 65535)+body
            assert csum.upper_layer_ok(ph,seg)
        ip_body = len(seg) if ip is None else ip
        if family == 4:
            declared = ip_body+20
            datagram = ipv4.IPv4Packet(src,dst,proto,seg).build()
            hdr = datagram[:2]+u16(declared)+datagram[4:20]
            hdr = hdr[:10]+u16(csum.ipv4_header_checksum(hdr))+hdr[12:]
            assert csum.verify(hdr)
        else:
            declared = ip_body
            datagram = ipv6.IPv6Packet(src,dst,proto,seg).build()
            hdr = datagram[:4]+u16(ip_body)+datagram[6:40]
        payload = (hdr+seg)[:size+len(seg)-cut] + pattern(extra)
        if raw_limit is not None:
            payload = payload[:raw_limit]
        frame = eth.EthFrame(BOARD,CLIENT,0x0800 if family == 4 else 0x86dd,payload).build()
        if not no_pad:
            frame += pattern(max(0, 60-len(frame)))
        raw = csum.append_fcs(frame)
        assert csum.check_fcs(raw)
        if gap is None:
            gap = 24 if response == 'none' else 500
            if echo and n > 100:
                gap = 3400
            elif signed and n > 100 and response != 'none':
                gap = 2600
        plan.append(Case(name,family,index,src,dst,raw,declared,ulen,response,answer,gap))

    def probe(label):
        add('probe_'+label,'plain')

    add('plain','plain')
    add('cmac','signed',n=68,signed=True)
    for count in (8,9,10,11):
        add(f'echo_{count}', 'echo', n=count, echo=True)
    for count in (1,2,3,4,17):
        add(f'ip_tail_{count}', 'plain', extra=count)
    add('ip_tail_to_mtu','plain',extra=mtu-56)
    add('ip_tail_over_mtu',extra=mtu-55)
    probe('tail')
    for count in (1,size-1,size,size+1,size+4,size+7,size+8):
        add(f'wire_ip_{count}',raw_limit=count,no_pad=True)
    probe('runt')
    for count in ([-20,-1] if family == 4 else []) + [0,1,3,4,5,6,7,8,9,55,57,56+2048,
                                                     65535-(20 if family == 4 else 0)]:
        add(f'ip_body_{count}',ip=count)
    probe('ip')
    for count in (0,1,7,8,9,55,57,56+2048,65535):
        add(f'udp_field_{count}',ulen=count)
    probe('udp_field')
    for count in (0,1,2,3,4,44,45,46,47,49,50,51,67,69):
        add(f'payload_{count}',n=count)
    probe('payload')
    for count in (1,2,3,4,7,11,15):
        add(f'cut_{count}',cut=count)
    for count in (57,mtu,mtu+1,1518,1519,2104,65535-(20 if family == 4 else 0)):
        add(f'short_both_{count}',ip=count,ulen=count)
    probe('cut')
    for delta in (-4,0,4):
        add(f'cmac_mtu_{delta:+}', 'signed' if delta <= 0 else 'none',
            n=mtu-8+delta,signed=True)
    probe('cmac')
    for delta in (-3,-2,-1,0,1):
        add(f'udp_mtu_{delta:+}',n=mtu-8+delta)
    probe('udp_mtu')
    for delta in (-1,0,1):
        add(f'echo_mtu_{delta:+}', 'echo' if delta <= 0 else 'none', n=mtu+delta,echo=True)
    probe('echo_mtu')
    return plan


def build(top, folder):
    folder.mkdir(parents=True,exist_ok=True)
    args = ['iverilog','-g2012','-DGLAUCIDE_SEPARATE_PHY_RESET',*replay.ordinary_flags(top),
            '-DCHECK_METADATA','-s','arty_channels_tb','-s','observe','-s','lengths','-s','integrity_monitor',
            '-o','sim',top,TB,replay.LEAP,HERE/'length.sv',HERE.parent/'integrity/monitor.sv']
    subprocess.run(args,cwd=folder,check=True,timeout=60)


def batches(plan):
    # The mixed server's IPv6 limiter is shared by a /64. Start each
    # subtest from reset to keep normal responses below the prefix quota.
    if plan[0].family == 4:
        return [plan]
    ends = [0, next(i for i,c in enumerate(plan) if c.name=='ip_tail_to_mtu'),
            next(i+1 for i,c in enumerate(plan) if c.name=='probe_payload'),len(plan)]
    groups = [plan[a:b] for a,b in zip(ends,ends[1:])]
    assert all(sum(c.response in ('plain','signed') for c in group) < 8 for group in groups)
    return groups


def path_for(folder, plan):
    return folder/f'v{plan[0].family}-{plan[0].index}.log'


def simulate(folder, plan):
    with (folder/'mii.hex').open('w') as stream:
        stream.write('00\n'*1500)
        for case in plan:
            for byte in PREAMBLE+case.raw:
                stream.write(f'{16 | (byte & 15):x}\n{16 | (byte >> 4):x}\n')
            stream.write('00\n'*case.gap)
    with path_for(folder,plan).open('w') as log:
        subprocess.run(['vvp','-n','sim','+li=0','+ticks=3000000'], cwd=folder,
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240)


def read_log(path, plan):
    lines = path.read_text().splitlines()
    assert not any('ERROR:' in s or 'FATAL:' in s for s in lines)
    assert any('$finish' in s for s in lines)
    events = defaultdict(lambda: defaultdict(list))
    tx = []
    for line in lines:
        if line.startswith('LENGTH '):
            _, number, channel, value = line.split()
            events[int(number)][channel].append(int(value, 16 if channel != 'rx' else 10))
        if line.startswith('TX '):
            _, cycle, nibble = line.split()
            tx.append((int(cycle),int(nibble,16)))
    assert set(events) == set(range(1,len(plan)+1))
    replies = list(unicast(tx))
    # IP parsers trim Ethernet padding. Check actual burst lengths separately.
    bursts = []
    for i, (cycle, nibble) in enumerate(tx):
        if not i or cycle != tx[i-1][0]+1:
            bursts.append(bytearray())
        b = bursts[-1]
        if i % 2:
            b[-1] |= nibble << 4
        else:
            b.append(nibble)
    assert len(bursts) == len(replies)+1
    first = eth.EthFrame.parse(bursts[0][8:-4])
    assert (first.src, first.dst, first.ethertype) == (BOARD, eth.BROADCAST, eth.ETHERTYPE_ARP)
    for burst, (version, packet) in zip(bursts[1:], replies, strict=True):
        end = 14+(20 if version == 4 else 40)+len(packet.payload)
        assert len(burst) == 8+max(end,60)+4
        assert burst[8+end:-4] == bytes(max(0,60-end))
    return events, replies


def words(channel, observed, expected, err=False):
    """Match all valid bytes, keep, last and err, including partial last beats."""
    assert len(observed) == (len(expected)+3)//4, (channel,len(observed),len(expected))
    for j,value in enumerate(observed):
        part = expected[4*j:4*j+4]
        keep = (0,8,12,14,15)[len(part)]
        last = j+1 == len(observed)
        assert value & 63 == (keep << 2) | (last << 1) | (last and err), (channel,j,hex(value))
        assert (value >> 6).to_bytes(4,'big')[:len(part)] == part, (channel,j)


def inspect(case, ev):
    v = case.family
    assert len(ev['rx']) == 1
    assert not any('6' in name if v == 4 else '4' in name for name in ev)
    oversize = len(case.raw) > 1518
    frame = case.raw[:1518][:-4]
    words('fcf',ev['fcf'],frame,oversize)
    # Only nonempty Ethernet payloads beyond the complete IP header produce
    # a transfer, sized at min(declared, available after the Ethernet cut).
    content = frame[14+case.size:]
    body = content[:max(0,case.ip_body)]
    ip_error = bool(body) and (oversize or len(body) != case.ip_body)
    echo = case.udp_len is None
    words('icmp',ev[f'i{v}p'],body if echo else b'',ip_error)
    words('ip',ev[f'u{v}p'],b'' if echo else body,ip_error)
    imeta = [(x >> 208) & 65535 for x in ev[f'u{v}m']]
    assert imeta == ([case.ip_body] if not echo and body else []), imeta
    udp_ok = (not echo and len(body)>8 and case.ip_body == case.udp_len
              and 8 < case.udp_len <= 1518)
    payload = body[8:] if udp_ok else b''
    words('udp',ev[f'n{v}p'],payload,ip_error)
    nmeta = [(x >> 128) & 65535 for x in ev[f'n{v}m']]
    assert nmeta == ([case.udp_len-8] if udp_ok else []), nmeta
    assert ev['decision'] == ([3] if case.response in ('plain','signed') else []), ev['decision']
    return dict(ip_version=v, index=case.index, case=case.name, wire_fcs=len(case.raw),
                ip_field=case.declared, udp_field=case.udp_len, ip_bytes=len(body),
                ip_err=int(ip_error) if body else '', udp_bytes=len(payload),
                udp_err=int(ip_error) if payload else '', reply=case.response)


def check_reply(case, observation):
    version, packet = observation
    assert (version,packet.src,packet.dst)==(case.family,case.dst,case.src)
    proto = packet.proto if version == 4 else packet.next_header
    if case.response == 'echo':
        assert proto == (1 if version == 4 else 58)
        assert packet.payload == case.echo_reply
        return
    assert proto == 17 and packet.payload[6:8] != bytes(2)
    result = udp.UdpDatagram.parse(packet.src,packet.dst,packet.payload)
    assert (result.sport,result.dport) == (123,24000+case.index)
    message = ntp.NtpPacket.parse(result.payload)
    assert (message.mode,message.vn,message.stratum,message.li)==(4,4,2,0)
    assert message.orig_ts == nonce(case.index) and message.recv_ts and message.xmit_ts
    key = 1 if case.response == 'signed' else 0
    assert len(result.payload)==(68 if key else 48)
    assert result.payload[48:] == replay.signature(result.payload[:48],key)


def check(folder, plan):
    events, replies = read_log(path_for(folder,plan),plan)
    results = []
    for j, case in enumerate(plan,1):
        try:
            results.append(inspect(case,events[j]))
        except AssertionError as exc:
            raise AssertionError((case.family,case.index,case.name,exc)) from exc
    incoming = [case for case in plan if case.response != 'none']
    assert len(incoming)==len(replies), (len(incoming),len(replies))
    for case, response in zip(incoming,replies,strict=True):
        try:
            check_reply(case,response)
        except AssertionError as exc:
            raise AssertionError((case.family,case.index,case.name,exc)) from exc
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top',type=Path)
    parser.add_argument('work',type=Path)
    parser.add_argument('--recheck',action='store_true')
    args = parser.parse_args()
    top, folder = args.top.resolve(),args.work.resolve()
    print('SHA256',hashlib.sha256(top.read_bytes()).hexdigest(),file=sys.stderr)
    if not args.recheck:
        build(top,folder)
    results = []
    for family in (4,6):
        for plan in batches(cases(family)):
            if not args.recheck:
                simulate(folder,plan)
            results.extend(check(folder,plan))
    writer = csv.DictWriter(sys.stdout,fieldnames=results[0],lineterminator='\n')
    writer.writeheader()
    writer.writerows(results)


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
