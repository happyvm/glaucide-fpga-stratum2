#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Server interleaved mode, observed from the actual MII request and response."""
import argparse
import csv
import io
from ipaddress import ip_address
from pathlib import Path
import subprocess
import sys

from score import verify
from tools.golden import arp, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_arty_channels import servo_startup_flags, BOARD, CLIENT, FRENCH_UPSTREAMS, LINK_LOCAL, TB, send, unicast

HERE = Path(__file__).resolve().parent
LEAP = TB.parents[3] / 'docs/reports/rust-review-20261222/leap.sv'
HOSTS = {4: (bytes([192, 168, 0, 180]), bytes([192, 168, 0, 250])), 6: LINK_LOCAL}
# Request n supplies the receive timestamp from request j (zero for classic).
# The second element in each tuple is the expected historical hit.
MODES = {
    'chain': [(0, False), (1, True), (2, True), (1, False)],
    'promote': [(0, False), (0, False), (1, True), (1, False)],
    'load': [(0, False), (1, True), (2, True), (1, False)],
    'peer': [(0, False), (1, False), (1, True), (1, False)],
    'wrap': [(0, False), (1, True), (2, True), (1, False)],
    'upstream': [(0, False), (1, True), (2, True), (1, False)],
    'key': [(0, False), (1, False), (1, True), (1, False)],
    'evict': [(0, False), (0, False), (0, False), (1, False)],
}


def signature(body, key):
    if not key:
        return b''
    # Public synthetic fixture: the ID itself encoded as a 128-bit integer.
    tag = subprocess.check_output(
        ['openssl', 'mac', '-cipher', 'AES-128-CBC', '-macopt',
         f'hexkey:{key:032x}', '-binary', 'CMAC'], input=body)
    return key.to_bytes(4, 'big') + tag


def addresses(family, offset):
    src, dst = HOSTS[family]
    if offset:
        src = src[:-1] + bytes([src[-1] + offset])
    return src, dst


def packet(out, family, src, dst, proto, payload):
    if family == 4:
        send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, proto, payload).build())
    else:
        send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, proto, payload).build())


def stimulus(folder, family, signed, mode, n, cookie):
    offset = int(mode == 'peer' and n == 2)
    if mode == 'evict':
        offset = (0, 1, 2, 0)[n - 1]
    src, dst = addresses(family, offset)
    key = (1024 if mode == 'key' and n == 2 else 1) if signed else 0
    port = 20500 + n
    rx = 0x1122334455000000 + n if cookie else 0
    tx = 0x7766554433000000 + n
    echoes = []
    out = io.StringIO()
    if mode == 'wrap' and n == 2:
        a, b = HOSTS[4]
        for seq in range(129):
            data = bytes((seq,)) * 18
            packet(out, 4, a, b, 1, icmp.IcmpEcho(8, 456, seq, data).build())
            out.write('00\n' * 84)
            echoes.append((4, icmp.IcmpEcho(0, 456, seq, data).build()))
    if mode == 'load' and n in (2, 3):
        for version in (4, 6):
            a, b = HOSTS[version]
            data = bytes((i + version + n) % 251 for i in range(1452))
            if version == 4:
                req = icmp.IcmpEcho(8, 123, n, data).build()
                ans = icmp.IcmpEcho(0, 123, n, data).build()
            else:
                req = icmpv6.Icmpv6Echo(128, 123, n, data).build(a, b)
                ans = icmpv6.Icmpv6Echo(129, 123, n, data).build(b, a)
            packet(out, version, a, b, 1 if version == 4 else 58, req)
            echoes.append((version, ans))
    body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=tx, orig_ts=cookie, recv_ts=rx).build()
    datagram = udp.UdpDatagram(port, 123, body + signature(body, key)).build(src, dst)
    packet(out, family, src, dst, 17, datagram)
    (folder / 'batch.hex').write_text(out.getvalue())
    return src, dst, port, key, tx, rx, echoes


def decode(lines, family, request, hit, history):
    src, dst, port, key, tx, rx, echoes = request
    trace = [(int(line.split()[1]), int(line.split()[2], 16))
             for line in lines if line.startswith('TX ')]
    replies = []
    actual = []
    for version, ip in unicast(trace):
        proto = ip.proto if version == 4 else ip.next_header
        if proto in (1, 58):
            assert (ip.dst, ip.src) == HOSTS[version]
            actual.append((version, ip.payload))
            continue
        assert proto == 17 and version == family and (ip.dst, ip.src) == (src, dst)
        assert ip.payload[6:8] != bytes(2)
        pkt = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert (pkt.sport, pkt.dport) == (123, port)
        reply = ntp.NtpPacket.parse(pkt.payload)
        assert (reply.mode, reply.vn, reply.li, reply.stratum) == (4, 4, 0, 2)
        assert reply.extensions == signature(pkt.payload[:48], key)
        assert reply.orig_ts == (rx if hit else tx), (hit, reply.orig_ts, rx, tx)
        if hit:
            assert reply.xmit_ts == history, (reply.xmit_ts, history)
        else:
            assert 0 < (reply.xmit_ts - reply.recv_ts) % (1 << 64) < (1 << 27)
        replies.append(reply)
    assert actual == echoes, (len(actual), len(echoes))
    (reply,) = replies
    # The independent monitor also correlates each capture to its MII burst,
    # committed cookie, return path and the appropriate history bank.
    caps = [int(line.split()[-1], 16) for line in lines if line.startswith('X02 CAP ')]
    assert len(caps) == len(echoes) + 1
    assert reply.recv_ts and caps[-1]
    return reply.recv_ts, caps[-1]


def check_upstream(lines):
    trace = [(int(line.split()[1]), int(line.split()[2], 16))
             for line in lines if line.startswith('TX ')]
    polls = []
    for version, ip in unicast(trace):
        assert version == 4 and ip.src == HOSTS[4][1] and ip.proto == 17
        assert ip.payload[6:8] != bytes(2)
        pkt = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert pkt.sport >= 49152 and pkt.dport == 123 and len(pkt.payload) == 48
        assert ntp.NtpPacket.parse(pkt.payload).mode == 3
        polls.append(str(ip_address(ip.dst)))
    assert len(set(polls)) == len(polls) == 4
    assert set(polls) <= set(FRENCH_UPSTREAMS)


def ordinary_flags(top):
    """Keep the original UTC preload when replaying older RTL."""
    flags = servo_startup_flags(top)
    if 'reg [4:0] tx_guard ' in Path(top).read_text():
        flags.append('-DORDINARY_DAY')
    return flags


def build(folder, top, phase):
    with (folder / 'gateway.hex').open('w') as stream:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, bytes([192, 168, 0, 1]), BOARD, HOSTS[4][1])
        send(stream, eth.ETHERTYPE_ARP, reply.build())
    source = TB.read_text()
    assert source.count('initial begin #8; forever #20 tx') == 1
    source = source.replace('initial begin #8; forever #20 tx', f'initial begin #{phase}; forever #20 tx')
    source = source[:source.index('    feed("mii.hex");')] + """
    repeat (1230) @(negedge rx);
    for (integer k = 1; k <= 4; k = k + 1) begin
      $display("NEXT %0d", k);
      $fflush();
      if ($fscanf(32'h80000000, "%d", n) != 1 || n != k)
        $fatal(1, "invalid stimulus number");
      feed("batch.hex");
      if ($test$plusargs("load") && (k==2 || k==3))
        repeat (4150) @(negedge rx);
      else
        repeat (870) @(negedge rx);
      if (k == 1 && $test$plusargs("upstream")) begin
        $display("POLL");
        @(negedge clk); dut.core.clock.acc = dut.core.clock.acc + (96'd1 << 62);
        repeat (750) @(negedge rx);
        feed("gateway.hex");
        repeat (500) @(negedge rx);
        @(negedge clk); dut.core.clock.acc = dut.core.clock.acc + (96'd3 << 62);
        repeat (1700) @(negedge rx);
        repeat (800) @(negedge rx);
      end
    end
    $display("NEXT 5");
    $finish;
  end
  initial #5000000 $fatal(1,"X02 timeout");
endmodule
"""
    (folder / 'tb.sv').write_text(source)
    subprocess.run(['iverilog', '-g2012', *ordinary_flags(top), '-DCHECK_METADATA', '-s', 'arty_channels_tb',
                    '-s', 'observe', '-s', 'x02_watch', '-o', 'sim', top, 'tb.sv', LEAP,
                    HERE / 'watch.sv'], check=True, cwd=folder)


def simulate(folder, family, signed, mode, phase):
    cmd = ['timeout', '120s', 'vvp', 'sim', '+li=0', f'+{mode}']
    lines = []
    cursor = 0
    cookies = [0]
    stamps = [0]
    plan = MODES[mode]
    expected_batch = 1
    with subprocess.Popen(cmd, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as proc:
        try:
            for raw in proc.stdout:
                line = raw.rstrip()
                lines.append(line)
                if line.startswith(('FATAL:', 'ERROR:')):
                    raise RuntimeError(line)
                if not line.startswith('NEXT '):
                    continue
                n = int(line.split()[1])
                assert n == expected_batch
                expected_batch += 1
                if n > 1:
                    j, hit = plan[n - 2]
                    batch = lines[cursor:]
                    if mode == 'upstream' and n == 2:
                        pos = batch.index('POLL')
                        check_upstream(batch[pos + 1:])
                        batch = batch[:pos]
                    cookie, stamp = decode(batch, family, request, hit, stamps[j])
                    cookies.append(cookie)
                    stamps.append(stamp)
                if n <= len(plan):
                    cursor = len(lines)
                    request = stimulus(folder, family, signed, mode, n, cookies[plan[n - 1][0]])
                    print(n, file=proc.stdin, flush=True)
            assert proc.wait() == 0 and len(cookies) == len(plan) + 1
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.stdout.read()
            (folder / f'{mode}-{family}-{int(signed)}-{phase}.log').write_text('\n'.join(lines)+'\n')
    return lines


def metrics(lines, mode, signed):
    result = verify(lines)
    assert result['server'] == 4 and result['hits'] == sum(hit for _, hit in MODES[mode])
    assert result['client'] == (4 if mode == 'upstream' else 0)
    assert result['control'] == 1 + {'upstream': 1, 'load': 4, 'wrap': 129}.get(mode, 0)
    assert result['old_hits'] == int(mode == 'promote' or (mode == 'peer' and signed))
    if mode == 'evict':
        assert result['promotions'] == 3 and result['saves'] == 4
    if mode in ('load', 'upstream'):
        assert result['max_pending'] >= 2
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--mode', action='append', choices=MODES)
    parser.add_argument('--ip', type=int, choices=(4, 6))
    parser.add_argument('--phase', action='append', type=int, choices=range(1, 20))
    args = parser.parse_args()
    if not __debug__:
        parser.error('Python assertions must be enabled')
    args.work.mkdir(exist_ok=True, parents=True)
    writer = None
    for phase in args.phase or (8, 13):
        build(args.work, args.top.resolve(), phase)
        for family in [args.ip] if args.ip else (4, 6):
            for signed in (False, True):
                for mode in args.mode or MODES:
                    if mode == 'wrap' and (not signed or family != 6):
                        continue
                    if mode in ('key', 'evict') and not signed:
                        continue
                    print(phase, family, signed, mode, file=sys.stderr, flush=True)
                    lines = simulate(args.work, family, signed, mode, phase)
                    result = metrics(lines, mode, signed)
                    row = dict(phase=phase, ip=family, signed=int(signed), mode=mode, **result)
                    if writer is None:
                        writer = csv.DictWriter(sys.stdout, row, lineterminator='\n')
                        writer.writeheader()
                    writer.writerow(row)
                    sys.stdout.flush()


if __name__ == '__main__':
    main()
