#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local MII-only recovery test. No network devices or sockets."""
from pathlib import Path
import argparse
import csv
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
sys.dont_write_bytecode = True
from tools.golden import arp, csum, eth, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_arty_channels import BOARD, PREAMBLE, LINK_LOCAL, ADDRESSES, UPSTREAM

A = eth.mac("02:00:00:00:00:0a")
B = eth.mac("02:00:00:00:00:0b")
IP4 = bytes([192, 168, 0, 250])
PEER4 = bytes([193, 171, 23, 163])
GATEWAY4 = bytes([192, 168, 0, 1])
GATEWAY6 = ipv6.addr("fe80::1")


def send(path, mac, kind, packet):
    frame = eth.EthFrame(BOARD, mac, kind, packet).build(pad=True)
    with path.open("w") as out:
        for byte in PREAMBLE + csum.append_fcs(frame):
            out.write(f"{16 | (byte & 15):x}\n{16 | (byte >> 4):x}\n")
        out.write("00\n" * 24)


def neighbor(path, mac, ip):
    if ip == 4:
        reply = arp.ArpPacket(arp.OP_REPLY, mac, GATEWAY4, BOARD, IP4)
        send(path, mac, eth.ETHERTYPE_ARP, reply.build())
    else:
        dst = LINK_LOCAL[1]
        na = icmpv6.NeighborAdvertisement(GATEWAY6, router=True, options=[(icmpv6.OPT_TLLA, mac)])
        packet = ipv6.IPv6Packet(GATEWAY6, dst, 58, na.build(GATEWAY6, dst), hop_limit=255)
        send(path, mac, eth.ETHERTYPE_IPV6, packet.build())


def answer(path, mac, ip, poll, ticks):
    packet, request = poll
    src, dst = packet.dst, packet.src
    origin = ntp.NtpPacket.parse(request.payload).xmit_ts
    t2 = ticks << 26
    payload = ntp.NtpPacket(mode=4, stratum=1, ref_id=b"GPS\0", ref_ts=t2 - 1000,
                            poll=6, precision=-24, orig_ts=origin, recv_ts=t2,
                            xmit_ts=t2 + 10).build()
    body = udp.UdpDatagram(123, request.sport, payload).build(src, dst)
    if ip == 4:
        send(path, mac, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 17, body).build())
    else:
        send(path, mac, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 17, body).build())


def build(work, generator, ip):
    command = [generator, work, "--with-client", "--native32", "--split-clocks"]
    if ip == 4:
        command.append("--aconet-upstream")
    subprocess.run(command, check=True, stdout=sys.stderr)
    subprocess.run(["iverilog", "-g2012", "-DCHECK_METADATA", "-s", "recovery",
                    "-o", "sim", "arty_top.v", HERE / "recovery.sv"], cwd=work, check=True)
    for mac, suffix in [(A, "a"), (B, "b")]:
        neighbor(work / f"gateway-{suffix}.hex", mac, ip)


def execute(work, ip, phase):
    args = ["vvp", "sim"]
    if ip == 6:
        args.append("+v6")
    if phase >= 1:
        args.append("+warm")
    if phase == 2:
        args.append("+reply")
    result = subprocess.run(args, cwd=work, text=True, stdout=subprocess.PIPE, timeout=300)
    log = result.stdout
    if result.returncode:
        raise RuntimeError(log[-600:])
    assert "ERROR:" not in log and "FATAL:" not in log
    return log


def frames(log):
    packets = []
    previous = -2
    for line in log.splitlines():
        if line.startswith("TX "):
            _, stage, tick, cycle, nibble = line.split()
            if int(cycle) != previous + 1:
                packets.append((int(stage), int(tick), []))
            assert (int(stage), int(tick)) == packets[-1][:2]
            packets[-1][2].append(int(nibble, 16))
            previous = int(cycle)
    for stage, tick, symbols in packets:
        assert len(symbols) % 2 == 0
        wire = bytes(lo | (hi << 4) for lo, hi in zip(symbols[::2], symbols[1::2]))
        assert wire.startswith(PREAMBLE) and csum.check_fcs(wire[8:])
        frame = eth.EthFrame.parse(wire[8:-4])
        assert frame.src == BOARD
        yield stage, tick, frame


def inspect(log, ip):
    events, polls, requests = [], [], []
    for line in log.splitlines():
        if line.startswith("EV "):
            _, stage, tick, action, peer = line.split()
            if int(peer) == int(ip == 6):
                events.append((int(stage), int(tick), action))
    for stage, tick, frame in frames(log):
        if frame.ethertype == eth.ETHERTYPE_ARP:
            body = arp.ArpPacket.parse(frame.payload)
            assert frame.dst == eth.BROADCAST and body.oper == arp.OP_REQUEST
            assert body.sha == BOARD and body.tpa == (GATEWAY4 if ip == 4 else UPSTREAM[4])
            # The default dual-stack profile also probes an on-link IPv4 peer.
            if ip == 4:
                requests.append((stage, tick))
            continue
        if ip == 4:
            assert frame.ethertype == eth.ETHERTYPE_IPV4
            packet = ipv4.IPv4Packet.parse(frame.payload)
            assert packet.proto == 17 and (packet.src, packet.dst) == (IP4, PEER4)
        else:
            assert frame.ethertype == eth.ETHERTYPE_IPV6
            packet = ipv6.IPv6Packet.parse(frame.payload)
            if packet.next_header == 58:
                req = icmpv6.NeighborSolicitation.parse(packet.src, packet.dst, packet.payload)
                assert req.target == GATEWAY6 and packet.dst == ipv6.solicited_node(GATEWAY6)
                assert frame.dst == ipv6.multicast_mac(packet.dst) and packet.hop_limit == 255
                requests.append((stage, tick))
                continue
            assert packet.next_header == 17
            assert (packet.src, packet.dst) == (ADDRESSES[6][1], UPSTREAM[6])
        assert packet.payload[6:8] != bytes(2)
        segment = udp.UdpDatagram.parse(packet.src, packet.dst, packet.payload)
        assert segment.dport == 123 and ntp.NtpPacket.parse(segment.payload).mode == 3
        assert frame.dst in (A, B)
        polls.append((stage, tick, frame.dst, (packet, segment)))
    return events, polls, requests


def reply_to(work, polls, ip, stage, name, mac):
    (tick, dest, request), = [(tick, dest, q) for s, tick, dest, q in polls if s == stage]
    assert dest == mac
    answer(work / f"{name}.hex", mac, ip, request, tick)


def measure(work, generator, ip):
    build(work, generator, ip)
    # First obtain the real wire nonce. Repeat the same waveform with a
    # matching reply, then use the observed return and restart nonces too.
    _, first, _ = inspect(execute(work, ip, 0), ip)
    reply_to(work, first, ip, 1, "warm", A)
    _, second, _ = inspect(execute(work, ip, 1), ip)
    reply_to(work, second, ip, 3, "return", A)
    reply_to(work, second, ip, 4, "restart", B)
    events, polls, requests = inspect(execute(work, ip, 2), ip)
    assert first == polls[:1] and second == polls

    def times(action):
        return [(s, tick) for s, tick, kind in events if kind == action]

    start = 16 if ip == 6 else 0
    assert times("cap") == [(0, start + 14)]
    assert requests == [(0, start + 2 * i) for i in range(8)] + [(1, start + 142), (4, start)]
    assert times("resolve") == requests
    assert times("poll") == [(s, t) for s, t, _, _ in polls]
    assert sorted(times("lookup")) == sorted(requests + times("poll"))
    assert [s for s, _, _, _ in polls] == [1] + [2] * 8 + [3, 4]
    assert times("sample") == [(s, t) for s, t, _, _ in polls if s != 2]
    # The eighth unanswered attempt expires just before the return poll.
    assert times("miss") == times("poll")[2:-1]
    stale = [(tick, mac) for stage, tick, mac, _ in polls if stage == 2]
    assert all(mac == A for tick, mac in stale)
    assert stale[-1][0] - polls[0][1] == (3 * 2 + 5 * 64) * 64
    labels = ["unavailable", "learn_A", "replace_by_B", "restore_A", "reset_with_B"]
    for s, t in sorted(set(requests + times("poll"))):
        mac = next((mac.hex(":") for stage, tick, mac, _ in polls if (stage, tick) == (s, t)), "")
        yield [ip, labels[s], t, int((s, t) in requests), mac, int((s, t) in times("miss")),
               int((s, t) in times("sample")), int((s, t) in times("cap"))]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error("Python assertions must be enabled")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["ip", "phase", "ticks_added_64Hz", "arp_or_ns", "ntp_dst_mac",
                     "miss", "sample", "retry_limit"])
    for ip in (4, 6):
        with tempfile.TemporaryDirectory() as work:
            writer.writerows(measure(Path(work), args.generator.resolve(), ip))
        print(f"IPv{ip}: stale gateway MAC reproduced for eight polls", file=sys.stderr)


if __name__ == "__main__":
    main()
