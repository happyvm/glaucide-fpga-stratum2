# SPDX-License-Identifier: Apache-2.0
"""MII test vectors and an independent checker for the IPv6 next hop."""

from ipaddress import IPv6Address
from struct import iter_unpack, pack
from zlib import crc32

LOCAL = bytes.fromhex("024e54500001")
LINK = IPv6Address("fe80::4e:54ff:fe50:1").packed
GLOBAL = IPv6Address("2001:db8:0:1::50:1").packed
PEER_MAC = bytes.fromhex("020000000042")
ROUTER = IPv6Address("fe80::1").packed
GROUP = IPv6Address("ff02::1:ff00:1").packed
ALL = IPv6Address("ff02::1").packed
LEAD = b"\x55" * 7 + b"\xd5"
SERVERS = [IPv6Address(f"2001:db8:99::{n}").packed for n in range(1, 5)]


def checksum(src, dst, proto, payload):
    data = src + dst + pack("!II", len(payload), proto) + payload
    total = sum(v for (v,) in iter_unpack("!H", data))
    while total > 65535:
        total = (total >> 16) + (total & 65535)
    return 65535 - total


def announce(solicited):
    """Complete NA, including router/override bits, TLLA option and FCS."""
    dst = LINK if solicited else ALL
    eth = LOCAL if solicited else bytes.fromhex("333300000001")
    flags = 0xE0000000 if solicited else 0xA0000000
    body = pack("!BBHI", 136, 0, 0, flags) + ROUTER + b"\x02\x01" + PEER_MAC
    check = checksum(ROUTER, dst, 58, body)
    header = pack("!IHBB", 6 << 28, len(body), 58, 255) + ROUTER + dst
    frame = eth + PEER_MAC + b"\x86\xdd" + header
    frame += body[:2] + pack("!H", check) + body[4:]
    return LEAD + frame + pack("<I", crc32(frame))


def inspect(raw):
    """Return NS or the index of the actual off-link NTP destination."""
    assert raw[:8] == LEAD
    frame = raw[8:-4]
    assert raw[-4:] == pack("<I", crc32(frame))
    assert frame[6:14] == LOCAL + b"\x86\xdd"
    ip = frame[14:]
    assert ip[0] >> 4 == 6 and int.from_bytes(ip[4:6], "big") == len(ip) - 40
    proto, hop, src, dst, body = ip[6], ip[7], ip[8:24], ip[24:40], ip[40:]
    assert checksum(src, dst, proto, body) == 0
    if proto == 58:
        assert frame[:6] == bytes.fromhex("3333ff000001")
        assert src in (LINK, GLOBAL) and dst == GROUP and hop == 255
        assert body[:2] == b"\x87\x00" and body[4:8] == bytes(4)
        assert body[8:] == ROUTER + b"\x01\x01" + LOCAL
        return "NS"
    assert proto == 17 and frame[:6] == PEER_MAC
    assert src == GLOBAL and dst in SERVERS
    assert len(body) == 56 and body[2:6] == pack("!HH", 123, 56)
    assert body[6:8] != bytes(2) and body[8] & 7 == 3
    return SERVERS.index(dst)
