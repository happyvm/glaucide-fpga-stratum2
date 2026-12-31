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
# Each case specifies a limit on accelerated network seconds since the
# first learning and how many resolution replies to drop during renewal.
CASES = {
    "ntp_only": (0, 0),
    "edge127": (127, 0),
    "edge128": (128, 0),
    "renew": (1000, 0),
    "retry": (1000, 1),
    "outage": (1000, 8),
}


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


def build(work, generator, ip, before):
    command = [generator, work, "--with-client", "--native32", "--split-clocks"]
    if ip == 4:
        command.append("--aconet-upstream")
    subprocess.run(command, check=True, stdout=sys.stderr)
    flags = ["-DBEFORE"] if before else []
    subprocess.run(["iverilog", "-g2012", "-DCHECK_METADATA", *flags, "-s", "recovery",
                    "-o", "sim", "arty_top.v", HERE / "recovery.sv"], cwd=work, check=True)
    for mac, suffix in [(A, "a"), (B, "b")]:
        neighbor(work / f"gateway-{suffix}.hex", mac, ip)


def execute(work, ip, case):
    limit, lost = CASES[case]
    args = ["timeout", "90s", "vvp", "sim", f"+limit={limit}", f"+lost={lost}"]
    if ip == 6:
        args.append("+v6")
    expected = [(1, A), (3, B if limit >= 128 else A), (4, B)]
    lines = []
    with subprocess.Popen(args, cwd=work, text=True, stdin=subprocess.PIPE,
                          stdout=subprocess.PIPE) as proc:
        try:
            for line in proc.stdout:
                lines.append(line)
                if line.startswith("ASK "):
                    stage, mac = expected.pop(0)
                    assert line.split() == ["ASK", str(stage)]
                    _, polls, _ = inspect("".join(lines), ip)
                    reply_to(work, polls, ip, stage, "answer", mac)
                    print(stage, file=proc.stdin, flush=True)
        except BaseException:
            proc.stdin.close()
            proc.stdout.read()
            raise
        log = "".join(lines)
        if proc.wait() or "ERROR:" in log or "FATAL:" in log:
            raise RuntimeError(log[-1200:])
    assert not expected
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
        assert len(segment.payload) in (48, 68)
        assert segment.dport == 123 and ntp.NtpPacket.parse(segment.payload).mode == 3
        assert frame.dst in (A, B)
        polls.append((stage, tick, frame.dst, (packet, segment)))
    return events, polls, requests


def reply_to(work, polls, ip, stage, name, mac):
    (tick, dest, request), = [(tick, dest, q) for s, tick, dest, q in polls if s == stage]
    assert dest == mac, (ip, stage, tick, dest, mac)
    answer(work / f"{name}.hex", mac, ip, request, tick)


def measure(work, ip, case):
    limit, lost = CASES[case]
    log = execute(work, ip, case)
    events, polls, requests = inspect(log, ip)

    def times(action):
        return [(s, tick) for s, tick, kind in events if kind == action]

    start = 16 if ip == 6 else 0
    warm = start + 144
    renew = warm + 134 * 64
    second_poll = renew + 4096
    elapsed = {(0, 0): 0, (4, 0): 0}
    for line in log.splitlines():
        if line.startswith("AT "):
            stage, tick, seconds = map(int, line.split()[1:])
            assert (stage, tick) not in elapsed
            expected = 0 if not limit else min(tick // 64, 2 + limit)
            assert seconds == expected, (case, ip, stage, tick, seconds, expected)
            elapsed[stage, tick] = seconds
    assert (2, warm + 127 * 64) in elapsed and (2, warm + 128 * 64) in elapsed
    # After the original cold miss, the first solicited answer learns A.
    expected = [(0, start + 2 * i) for i in range(8)] + [(1, warm - 2)]
    learned = [(1, warm - 2)]
    caps = [(0, start + 14)]
    stale = [(2, warm + dt * 64) for dt in (2, 4, 6, 70)]
    misses = stale[1:] + [(2, warm + 127 * 64)]
    if limit < 128:
        # Clock-only control or one network tick short. B may not replace A.
        recovered = (3, renew, A)
    else:
        expected.extend((3, renew + 2 * i) for i in range(lost))
        if lost == 8:
            # One failed poll counts once, irrespective of resolution retries.
            caps.append((3, renew + 14))
            misses.append(caps[-1])
        solicited = second_poll if lost == 8 else renew + 2 * lost
        expected.append((3, solicited))
        learned.append((3, solicited))
        recovered = (3, solicited + 2, B)
    # After a reset, B also works on the first cold resolution.
    expected.append((4, start))
    learned.append((4, start))
    assert requests == expected, (ip, case, requests, expected)
    assert times("resolve") == requests
    assert times("learned") == learned, (times("learned"), learned)
    assert times("cap") == caps
    assert times("miss") == misses, (times("miss"), misses)
    assert times("poll") == [(s, t) for s, t, _, _ in polls]
    assert sorted(times("lookup")) == sorted(requests + times("poll"))
    assert [row[:3] for row in polls] == (
        [(1, warm, A)] + [(s, t, A) for s, t in stale] + [recovered, (4, start + 2, B)])
    assert times("sample") == [(1, warm), recovered[:2], (4, start + 2)]
    assert set((s, t) for s, t, _ in events) <= elapsed.keys()
    labels = ["unavailable", "learn_A", "replace_by_B",
              "renew_B" if limit >= 128 else "restore_A", "reset_with_B"]
    for s, t in sorted(elapsed):
        if ip == 6 and (s, t) in ((0, 0), (4, 0)):
            continue
        mac = next((mac.hex(":") for stage, tick, mac, _ in polls if (stage, tick) == (s, t)), "")
        yield [ip, case, labels[s], t, elapsed[s, t], int((s, t) in requests),
               int((s, t) in learned), mac, int((s, t) in misses),
               int((s, t) in times("sample")), int((s, t) in caps)]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    parser.add_argument("--before", action="store_true", help="archived RTL without age_div")
    parser.add_argument("--case", choices=CASES, action="append", help="restrict scenarios")
    parser.add_argument("--ip", type=int, choices=(4, 6), help="restrict the address family")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Python assertions must be enabled")
    cases = args.case or (["ntp_only"] if args.before else list(CASES))
    if args.before and cases != ["ntp_only"]:
        parser.error("only the NTP time control is available on archived RTL")
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["ip", "case", "phase", "ticks_added_64Hz", "network_seconds", "arp_or_ns",
                     "learned", "ntp_dst_mac", "miss", "sample", "retry_limit"])
    for ip in [args.ip] if args.ip else (4, 6):
        with tempfile.TemporaryDirectory() as work:
            build(Path(work), args.generator.resolve(), ip, args.before)
            for case in cases:
                writer.writerows(measure(Path(work), ip, case))
                print(f"IPv{ip} {case}: PASS", file=sys.stderr)


if __name__ == "__main__":
    main()
