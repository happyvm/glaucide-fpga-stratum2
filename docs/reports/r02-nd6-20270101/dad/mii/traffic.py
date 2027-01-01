# SPDX-License-Identifier: Apache-2.0
"""Build virtual MII frames and check the response seen at the output pins."""

import sys
from pathlib import Path
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[4]))
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import ALL, GLOBAL, LEAD, LINK, LOCAL, checksum

from tools.golden import arp, csum, eth, icmpv6, ipv4, ipv6, ntp, udp

TARGETS = LINK, GLOBAL, bytes((192, 168, 0, 250))
CLIENTS = ipv6.addr("fe80::42"), ipv6.addr("2001:db8:0:1::43"), bytes((192, 168, 0, 44))
MACS = tuple(eth.mac(f"02:00:00:00:00:{n}") for n in ("42", "43", "44"))
OTHER = ipv6.addr("2001:db8:0:2::50:1")
ZERO = bytes(16)
PORT = 49152
ORIGIN = 0xEFFFFFFF12340000


def request(kind, index, tag):
    target = TARGETS[index]
    src, mac = CLIENTS[index], MACS[index]
    dest_mac = LOCAL
    dst = target
    if kind == "ntp":
        req = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=ORIGIN + tag).build()
        body = udp.UdpDatagram(PORT + tag, 123, req).build(src, dst)
        ip = (ipv4.IPv4Packet if index == 2 else ipv6.IPv6Packet)(src, dst, 17, body)
    elif kind == "echo":
        body = icmpv6.Icmpv6Echo(128, 0x1234, tag, b"probe123").build(src, dst)
        ip = ipv6.IPv6Packet(src, dst, 58, body)
    else:
        if kind == "other":
            target = OTHER
        if kind in ("na", "bare", "solicited", "group", "group_solicited"):
            src, dst = (
                target,
                ipv6.solicited_node(target) if kind.startswith("group") else ALL,
            )
            options = [] if kind == "bare" else [(icmpv6.OPT_TLLA, mac)]
            msg = icmpv6.NeighborAdvertisement(
                target, solicited=kind.endswith("solicited"), options=options
            )
        else:
            assert kind in ("lookup", "probe", "slla", "same_mac", "other", "low_hop")
            dst = ipv6.solicited_node(target)
            if kind != "lookup":
                src = ZERO
            if kind == "same_mac":
                mac = LOCAL
            options = [(icmpv6.OPT_SLLA, mac)] if kind in ("lookup", "slla") else []
            msg = icmpv6.NeighborSolicitation(target, options)
        dest_mac = ipv6.multicast_mac(dst)
        ip = ipv6.IPv6Packet(
            src,
            dst,
            58,
            msg.build(src, dst),
            hop_limit=254 if kind == "low_hop" else 255,
        )
    kind_ip = eth.ETHERTYPE_IPV4 if index == 2 else eth.ETHERTYPE_IPV6
    frame = eth.EthFrame(dest_mac, mac, kind_ip, ip.build())
    wire = LEAD + csum.append_fcs(frame.build())
    assert decode(wire)[0] == frame
    return wire


def decode(raw):
    assert raw[:8] == LEAD
    assert raw[-4:] == crc32(raw[8:-4]).to_bytes(4, "little")
    frame = eth.EthFrame.parse(raw[8:-4])
    if frame.ethertype == eth.ETHERTYPE_ARP:
        return frame, None
    if frame.ethertype == eth.ETHERTYPE_IPV4:
        ip = ipv4.IPv4Packet.parse(frame.payload)
        assert (
            not ip.is_fragment
            and ip.proto == 17
            and len(frame.payload) == 20 + len(ip.payload)
        )
    else:
        assert frame.ethertype == eth.ETHERTYPE_IPV6
        ip = ipv6.IPv6Packet.parse(frame.payload)
        assert len(frame.payload) == 40 + len(ip.payload)
        assert checksum(ip.src, ip.dst, ip.next_header, ip.payload) == 0
    return frame, ip


def check_response(raw, kind, index, tag):
    frame, ip = decode(raw)
    assert frame.src == LOCAL
    target = TARGETS[index]
    if kind == "arp":
        assert ip is None and frame.dst == eth.BROADCAST
        assert arp.ArpPacket.parse(frame.payload) == arp.ArpPacket(
            arp.OP_REQUEST, LOCAL, TARGETS[2], bytes(6), bytes((192, 168, 0, 1))
        )
    elif kind == "ns":
        group = ipv6.solicited_node(target)
        assert frame.dst == ipv6.multicast_mac(group)
        assert (
            ip.src == ZERO
            and ip.dst == group
            and ip.hop_limit == 255
            and ip.next_header == 58
        )
        assert ip.payload == icmpv6.NeighborSolicitation(target).build(ZERO, group)
    elif kind == "na":
        assert frame.dst == ipv6.multicast_mac(ALL)
        assert (
            ip.src == target
            and ip.dst == ALL
            and ip.hop_limit == 255
            and ip.next_header == 58
        )
        expected = icmpv6.NeighborAdvertisement(
            target, solicited=False, options=[(icmpv6.OPT_TLLA, LOCAL)]
        )
        assert ip.payload == expected.build(target, ALL)
    else:
        assert (
            frame.dst == MACS[index] and ip.src == target and ip.dst == CLIENTS[index]
        )
        if kind == "echo":
            assert ip.next_header == 58
            assert ip.payload == icmpv6.Icmpv6Echo(129, 0x1234, tag, b"probe123").build(
                target, CLIENTS[index]
            )
        else:
            assert kind == "ntp" and (index == 2 or ip.next_header == 17)
            assert ip.payload[6:8] != bytes(2)
            packet = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
            assert (packet.sport, packet.dport, len(packet.payload)) == (
                123,
                PORT + tag,
                48,
            )
            response = ntp.NtpPacket.parse(packet.payload)
            assert (
                response.mode == 4
                and response.vn == 4
                and response.orig_ts == ORIGIN + tag
            )
            assert response.li == ntp.LI_UNSYNC and response.stratum == 16
            assert 0 < response.recv_ts < response.xmit_ts
