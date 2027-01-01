#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise startup, two external DAD probes and unicast NTP on the simulated Arty."""

import argparse
import csv
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from zlib import crc32

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import ALL, GLOBAL, LEAD, LINK, LOCAL, checksum

from tools.golden import arp, csum, eth, icmpv6, ipv6, ntp, udp

TARGETS = (LINK, GLOBAL)
CLIENTS = (ipv6.addr("fe80::42"), ipv6.addr("2001:db8:0:1::43"))
MACS = (eth.mac("02:00:00:00:00:42"), eth.mac("02:00:00:00:00:43"))
PORTS = (49152, 49153)
TOKENS = (0xEFFFFFFF12345678, 0xEFFFFFFF87654321)


def inputs():
    # Two hosts check tentative addresses. Neither uses the tentative
    # address as a source. The subsequent NTP clients are distinct hosts.
    for i, target in enumerate(TARGETS):
        group = ipv6.solicited_node(target)
        ns = icmpv6.NeighborSolicitation(target).build(bytes(16), group)
        ip = ipv6.IPv6Packet(bytes(16), group, 58, ns, hop_limit=255)
        mac = eth.mac(f"02:00:00:00:00:{10+i:02x}")
        yield eth.EthFrame(ipv6.multicast_mac(group), mac, eth.ETHERTYPE_IPV6, ip.build())
    for i, target in enumerate(TARGETS):
        src = CLIENTS[i]
        poll = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=TOKENS[i]).build()
        body = udp.UdpDatagram(PORTS[i], 123, poll).build(src, target)
        ip = ipv6.IPv6Packet(src, target, 17, body)
        yield eth.EthFrame(LOCAL, MACS[i], eth.ETHERTYPE_IPV6, ip.build())


def stimulus():
    symbols = [0] * 2500
    for frame in inputs():
        raw = LEAD + csum.append_fcs(frame.build())
        assert decode(raw)[0] == frame
        for octet in raw:
            symbols.extend([16 | (octet & 15), 16 | (octet >> 4)])
        symbols.extend([0] * 800)
    return "".join(f"{word:02x}\n" for word in symbols)


def decode(raw):
    assert raw[:8] == LEAD
    assert raw[-4:] == crc32(raw[8:-4]).to_bytes(4, "little")
    frame = eth.EthFrame.parse(raw[8:-4])
    if frame.ethertype == eth.ETHERTYPE_ARP:
        return frame, None
    assert frame.ethertype == eth.ETHERTYPE_IPV6
    packet = ipv6.IPv6Packet.parse(frame.payload)
    assert len(frame.payload) == 40 + len(packet.payload)
    assert checksum(packet.src, packet.dst, packet.next_header, packet.payload) == 0
    return frame, packet


def check_na(raw, target):
    frame, ip = decode(raw)
    assert frame.src == LOCAL and frame.dst == ipv6.multicast_mac(ALL)
    assert ip.src == target and ip.dst == ALL and ip.hop_limit == 255 and ip.next_header == 58
    expected = icmpv6.NeighborAdvertisement(
        target, solicited=False, override=True, options=[(icmpv6.OPT_TLLA, LOCAL)]
    )
    assert ip.payload == expected.build(target, ALL)


def check_ntp(raw, i):
    frame, ip = decode(raw)
    assert frame.src == LOCAL and frame.dst == MACS[i]
    assert ip.src == TARGETS[i] and ip.dst == CLIENTS[i] and ip.next_header == 17
    packet = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
    assert (packet.sport, packet.dport) == (123, PORTS[i]) and len(packet.payload) == 48
    answer = ntp.NtpPacket.parse(packet.payload)
    assert answer.mode == ntp.MODE_SERVER and answer.vn == 4 and answer.orig_ts == TOKENS[i]
    assert answer.li == ntp.LI_UNSYNC and answer.stratum == 16
    assert 0 < answer.recv_ts < answer.xmit_ts
    return [eth.mac_str(frame.dst), answer.li, answer.stratum]


def check(log):
    def records(key):
        return [s.split()[1:] for s in log.splitlines() if s.startswith(key + " ")]

    (end, count), = records("END")
    frames = [(int(t), bytes.fromhex(raw)) for t, raw in records("FRAME")]
    rx = [int(t) for t, in records("RX")]
    dad = [int(t) for t, in records("DAD")]
    assert len(frames) == int(count) == 5 and len(rx) == 4 and len(dad) == 2
    # The unmodified top starts IPv4 router discovery before the first RX.
    start, raw = frames[0]
    assert 0 < start < 100_000 <= rx[0]
    first, ip = decode(raw)
    assert ip is None and first.src == LOCAL and first.dst == eth.BROADCAST
    expected = arp.ArpPacket(
        arp.OP_REQUEST, LOCAL, bytes((192, 168, 0, 250)), bytes(6), bytes((192, 168, 0, 1))
    )
    assert arp.ArpPacket.parse(first.payload) == expected
    # Require every complete reply before the next stimulus or end of run.
    boundaries = [*rx, int(end)]
    for i, (sfd, raw) in enumerate(frames[1:]):
        assert rx[i] < sfd < sfd + (len(raw) - 8) * 80 + 40 < boundaries[i+1]
    result = []
    for i, target in enumerate(TARGETS):
        na_time, raw_na = frames[i+1]
        ntp_time, raw_ntp = frames[i+3]
        assert rx[i] < dad[i] < na_time
        check_na(raw_na, target)
        details = check_ntp(raw_ntp, i)
        result.append([
            ("link", "gua")[i], start, rx[i], na_time, rx[i+2], ntp_time, *details, end,
        ])
    return result


def simulate(top, work):
    with tempfile.TemporaryDirectory(dir=work) as folder:
        stream = stimulus()
        (Path(folder) / "mii.hex").write_text(stream)
        subprocess.run(
            [
                "iverilog", "-g2012", "-s", "dad_tb", "-o", "sim", HERE / "dad.sv", top,
                *(ROOT / "rtl/hdl" / f"arty_debug_{k}.v"
                  for k in ("load", "sfd", "peers", "samples", "uart")),
            ],
            cwd=folder, env=dict(os.environ, TMPDIR=folder), timeout=90, check=True,
        )
        p = subprocess.run(
            ["vvp", "sim", f"+words={len(stream.splitlines())}"],
            cwd=folder, text=True, stdout=subprocess.PIPE, timeout=90, check=False,
        )
        try:
            p.check_returncode()
            return check(p.stdout)
        except (subprocess.CalledProcessError, ValueError, AssertionError):
            print(p.stdout, file=sys.stderr)
            raise


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow([
        "profile", "sha256", "target", "arp_sfd_ns", "dad_rx_start_ns", "na_sfd_ns",
        "ntp_rx_start_ns", "ntp_sfd_ns", "ntp_dst_mac", "li", "stratum", "end_ns",
    ])
    baseline = None
    for name, directory in (("compact", "rtl"), ("sfd", "synth/rtl")):
        top = (args.profiles / directory / "arty_top.v").resolve()
        output = simulate(top, args.work.resolve())
        if baseline is None:
            baseline = output
        assert baseline == output
        digest = hashlib.sha256(top.read_bytes()).hexdigest()
        writer.writerows([name, digest, *row] for row in output)


if __name__ == "__main__":
    main()
