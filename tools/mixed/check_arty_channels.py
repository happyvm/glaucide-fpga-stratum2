#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare stock and optimized Arty channels at the simulated MII pins."""
import argparse
from collections import Counter
from ipaddress import ip_address
from pathlib import Path
import subprocess
import tempfile

from tools.golden import arp, csum, eth, icmp, icmpv6, ipv4, ipv6, ntp, udp
from tools.mixed.check_server_cmac import KEYS, mac

TB = Path(__file__).resolve().parents[2] / "rtl/hdl/tests/arty_channels_tb.sv"
BOARD = eth.mac("02:4e:54:50:00:01")
CLIENT = eth.mac("02:00:00:00:00:02")
PREAMBLE = b"\x55" * 7 + b"\xd5"
ADDRESSES = {
    4: (bytes([192, 0, 2, 2]), bytes([192, 0, 2, 10])),
    6: (ipv6.addr("2001:db8:0:1::2"), ipv6.addr("2001:db8:0:1::50:1")),
}
LINK_LOCAL = (ipv6.addr("fe80::2"), ipv6.addr("fe80::4e:54ff:fe50:1"))
UPSTREAM = {4: bytes([192, 0, 2, 1]), 6: ipv6.addr("2001:db8::1")}
# Keep this reviewed BoardFrance list independent of the emitted Verilog.
FRENCH_UPSTREAMS = Counter(["82.65.124.136", "176.137.36.37", "109.190.177.203", "82.64.171.216"])


def servo_startup_flags(top):
    """Select the synthetic lock preload for the generated servo version."""
    return ["-DSERVO_EPOCH"] if "reg need_correction " in Path(top).read_text() else []


def send(out, kind, packet, dest=BOARD):
    frame = eth.EthFrame(dest, CLIENT, kind, packet).build(pad=True)
    for byte in PREAMBLE + csum.append_fcs(frame):
        out.write(f"{16 | (byte & 15):x}\n{16 | (byte >> 4):x}\n")
    out.write("00\n" * 24)


def ipv6_control(out):
    """Exercise all three admitted destinations and the original UDP quote."""
    expected = []
    src, dst = LINK_LOCAL
    sn = ipv6.solicited_node(dst)
    ns = icmpv6.NeighborSolicitation(dst, [(icmpv6.OPT_SLLA, CLIENT)])
    ip = ipv6.IPv6Packet(src, sn, 58, ns.build(src, sn), hop_limit=255)
    send(out, eth.ETHERTYPE_IPV6, ip.build(), ipv6.multicast_mac(sn))
    na = icmpv6.NeighborAdvertisement(dst, options=[(icmpv6.OPT_TLLA, BOARD)])
    expected.append((dst, src, 255, na.build(dst, src)))

    for seq, (src, dst) in enumerate([LINK_LOCAL, ADDRESSES[6]]):
        req = icmpv6.Icmpv6Echo(128, 0x1234, seq, b"odd payload")
        rep = icmpv6.Icmpv6Echo(129, req.ident, seq, req.data)
        send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 58, req.build(src, dst)).build())
        expected.append((dst, src, 64, rep.build(dst, src)))

    src, dst = ADDRESSES[6]
    fragment = bytes.fromhex("11000000abcdef01")
    datagram = udp.UdpDatagram(51966, 124, b"closed").build(src, dst)
    quoted = ipv6.IPv6Packet(src, dst, 44, fragment + datagram, hop_limit=33,
                             traffic_class=0xab, flow_label=0x12345).build()
    send(out, eth.ETHERTYPE_IPV6, quoted)
    error = bytes.fromhex("0104000000000000") + quoted
    check = csum.upper_layer_checksum(csum.pseudo_header_v6(dst, src, 58, len(error)), error)
    expected.append((dst, src, 64, error[:2] + check.to_bytes(2, "big") + error[4:]))
    return expected


def rejected(out):
    src, dst = ADDRESSES[6]
    payload = ntp.NtpPacket(xmit_ts=0x123456789ABCFFFF).build()
    # Exercise foreign addresses in each destination class, including the
    # canonical miss representative itself and a near match to solicited-node.
    ll = LINK_LOCAL[1]
    sn = ipv6.solicited_node(ll)
    for foreign, mac_dst in [
        (dst[:-1] + b"\x03", BOARD),
        (ll[:-1] + b"\x03", BOARD),
        (sn[:-1] + b"\x03", ipv6.multicast_mac(sn)),
        (bytes(16), BOARD),
    ]:
        wrong = udp.UdpDatagram(40001, 123, payload).build(src, foreign)
        send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, foreign, 17, wrong).build(), mac_dst)
    segment = udp.UdpDatagram(40001, 123, payload).build(src, dst)
    for offset in [4, 44]:  # high length bits matter until UDP validation
        bad = bytearray(ipv6.IPv6Packet(src, dst, 17, segment).build())
        bad[offset] |= 8
        send(out, eth.ETHERTYPE_IPV6, bytes(bad))


def upstream(directory):
    with (directory / "neighbors.hex").open("w") as out:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, UPSTREAM[4], BOARD, ADDRESSES[4][1])
        send(out, eth.ETHERTYPE_ARP, reply.build())
        router = ipv6.addr("fe80::1")
        dst = LINK_LOCAL[1]
        na = icmpv6.NeighborAdvertisement(router, router=True, options=[(icmpv6.OPT_TLLA, CLIENT)])
        ip = ipv6.IPv6Packet(router, dst, 58, na.build(router, dst), hop_limit=255)
        send(out, eth.ETHERTYPE_IPV6, ip.build())
    with (directory / "late.hex").open("w") as out:
        # Deliberately stale replies exercise client RX and the merge. They
        # must not elicit server traffic.
        payload = ntp.NtpPacket(mode=4, stratum=1, orig_ts=1, xmit_ts=2).build()
        for version, src in UPSTREAM.items():
            dst = ADDRESSES[version][1]
            segment = udp.UdpDatagram(123, 65535, payload).build(src, dst)
            if version == 4:
                send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 17, segment).build())
            else:
                send(out, eth.ETHERTYPE_IPV6, ipv6.IPv6Packet(src, dst, 17, segment).build())


def stimulus(path):
    expected = {}
    with path.open("w") as out:
        cases = [(4, 0), (6, 1), (6, 0), (4, 1024), (6, 1024), (6, 0)]
        for i, (version, key) in enumerate(cases):
            src, dst = ADDRESSES[version] if i < 4 else LINK_LOCAL
            sport = 40000 if i < 4 else 65535 - i
            payload = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=0x123456789ABC0000 + i).build()
            if key:
                payload += key.to_bytes(4, "big") + mac(payload, key)
            expected[payload[40:48]] = (src, dst, sport, key)
            segment = udp.UdpDatagram(sport, 123, payload).build(src, dst)
            if version == 4:
                ip = ipv4.IPv4Packet(src, dst, ipv4.PROTO_UDP, segment)
                kind = eth.ETHERTYPE_IPV4
            else:
                ip = ipv6.IPv6Packet(src, dst, ipv6.NH_UDP, segment)
                kind = eth.ETHERTYPE_IPV6
            send(out, kind, ip.build())
        rejected(out)
        control = ipv6_control(out)
        src, dst = ADDRESSES[4]
        echo = icmp.IcmpEcho(icmp.TYPE_ECHO_REQUEST, 0x1234, 0x4321, b"IPv4 echo")
        reply = icmp.IcmpEcho(icmp.TYPE_ECHO_REPLY, echo.ident, echo.seq, echo.data)
        send(out, eth.ETHERTYPE_IPV4, ipv4.IPv4Packet(src, dst, 1, echo.build()).build())
        control.append((dst, src, 64, reply.build()))
    return expected, control


def simulate(generator, directory, *options):
    keys = directory / "public.keys"
    keys.write_text("".join(f"{i} AES128 HEX:{k}\n" for i, k in KEYS.items()))
    args = [generator, directory, "--with-client", "--native32", "--split-clocks",
            f"--cmac-server-keys={keys}", *options]
    subprocess.run(args, check=True)
    subprocess.run(["iverilog", "-g2012", "-DCHECK_METADATA", "-DCHECK_SELECTION",
                    "-s", "arty_channels_tb", "-o", "sim",
                    "arty_top.v", TB], cwd=directory, check=True)
    scenario = "+all_slots" if "--fr-upstream" in options else "+cover_all"
    result = subprocess.run(["vvp", "sim", "+upstream", scenario], cwd=directory,
                            text=True, timeout=180, stdout=subprocess.PIPE)
    log = result.stdout
    if result.returncode or "ERROR:" in log:
        raise ValueError(f"RTL simulation failed\n{log[-800:]}")
    trace = []
    for line in log.splitlines():
        if line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
    return trace


def unicast(trace):
    frames = []
    previous = -2
    for cycle, nibble in trace:
        if cycle != previous + 1:
            frames.append([])
        frames[-1].append(nibble)
        previous = cycle
    for nibbles in frames:
        if len(nibbles) % 2:
            raise ValueError("half-byte at end of MII frame")
        wire = bytes(lo | (hi << 4) for lo, hi in zip(nibbles[::2], nibbles[1::2]))
        if not wire.startswith(PREAMBLE) or not csum.check_fcs(wire[8:]):
            raise ValueError("bad Ethernet preamble or FCS")
        frame = eth.EthFrame.parse(wire[8:-4])
        if frame.dst[0] & 1:  # upstream neighbour resolution
            continue
        if (frame.src, frame.dst) != (BOARD, CLIENT):
            raise ValueError("unexpected unicast MAC address")
        version = {eth.ETHERTYPE_IPV4: 4, eth.ETHERTYPE_IPV6: 6}[frame.ethertype]
        ip = (ipv4.IPv4Packet if version == 4 else ipv6.IPv6Packet).parse(frame.payload)
        yield version, ip


def check_replies(trace, expected, control):
    polls = UPSTREAM.copy()
    for version, ip in unicast(trace):
        if version == 6 and ip.next_header == ipv6.NH_ICMPV6:
            control.remove((ip.src, ip.dst, ip.hop_limit, ip.payload))
            continue
        if version == 4 and ip.proto == 1:
            control.remove((ip.src, ip.dst, ip.ttl, ip.payload))
            continue
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        reply = segment.payload
        if segment.dport == 123:
            # Board uses symmetric ports. BoardFrance randomizes its source.
            if (ip.dst != polls.pop(version) or ip.src != ADDRESSES[version][1]
                    or segment.sport != 123 or len(reply) != 48 or reply[0] & 7 != 3):
                raise ValueError("unexpected upstream poll")
            continue
        src, dst, port, key = expected.pop(reply[24:32])
        if ((ip.dst, ip.src) != (src, dst)
                or (segment.sport, segment.dport) != (123, port) or reply[0] & 7 != 4):
            raise ValueError("unexpected IP, UDP or NTP reply header")
        tag = key.to_bytes(4, "big") + mac(reply[:48], key) if key else b""
        if len(reply) != 48 + len(tag) or reply[48:] != tag:
            raise ValueError("bad reply length, key ID or CMAC")
    if expected:
        raise ValueError(f"missing replies for {list(expected.values())}")
    if control:
        raise ValueError(f"missing ICMP replies: {control}")
    if polls:
        raise ValueError(f"missing upstream polls: {polls}")


def check_french_polls(full, packed, local):
    """Require one poll per approved destination in each metadata mode."""
    errors = []
    packed_polls = list(unicast(packed))
    for mode, polls in (("full", unicast(full)), ("compact", packed_polls)):
        seen = Counter(str(ip_address(ip.dst)) for _, ip in polls)
        if seen != FRENCH_UPSTREAMS:
            errors.append(f"{mode}: missing {dict(FRENCH_UPSTREAMS - seen)}, "
                          f"unexpected {dict(seen - FRENCH_UPSTREAMS)}")
    if errors:
        raise ValueError("wrong French upstreams: " + "; ".join(errors))
    if full != packed:
        raise ValueError("TX cycle or data mismatch for French upstreams")
    for version, ip in packed_polls:
        if version != 4 or ip.src != local or ip.proto != ipv4.PROTO_UDP:
            raise ValueError("unexpected French upstream IP header")
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        if (segment.sport < 49152 or segment.dport != 123
                or len(segment.payload) != 48 or segment.payload[0] & 7 != 3):
            raise ValueError("unexpected French upstream poll")


def french_polls(generator, directory):
    """Resolve the gateway in simulation and check all four ephemeral ports."""
    local = bytes([192, 168, 0, 250])
    gateway = bytes([192, 168, 0, 1])
    (directory / "mii.hex").write_text("00\n")
    (directory / "late.hex").write_text("00\n")
    with (directory / "neighbors.hex").open("w") as out:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, gateway, BOARD, local)
        send(out, eth.ETHERTYPE_ARP, reply.build())
    full = simulate(generator, directory, "--fr-upstream", "--full-metadata")
    packed = simulate(generator, directory, "--fr-upstream")
    check_french_polls(full, packed, local)
    print(f"PASS: {len(packed)} identical MII nibbles and cycles, four French ephemeral polls")


def run(generator):
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        expected, control = stimulus(directory / "mii.hex")
        upstream(directory)
        reference = simulate(generator, directory, "--stock-channels")
        stock = (directory / "arty_top.v").read_bytes()
        for options in [("--full-metadata",), ("--full-selection-queues",), ()]:
            candidate = simulate(generator, directory, *options)
            current = (directory / "arty_top.v").read_bytes()
            if stock == current:
                raise ValueError("the generator emitted the same RTL for both channel options")
            stock = current
            if candidate != reference:
                raise ValueError(f"TX cycle or data mismatch against TxHDL with {options}")
        check_replies(candidate, expected, control)
        print(f"PASS: {len(candidate)} identical MII nibbles and cycles, "
              "six NTP replies (IPv4/IPv6 plain and CMAC), five ICMP replies, "
              "six drops, two upstream polls and two stale replies")
        french_polls(generator, directory)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    run(parser.parse_args().generator.resolve())
