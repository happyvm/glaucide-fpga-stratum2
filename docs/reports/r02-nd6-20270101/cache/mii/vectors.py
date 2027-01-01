# SPDX-License-Identifier: Apache-2.0
"""Static IPv6 next hops and complete MII input and output packets."""

import sys
from dataclasses import dataclass
from ipaddress import IPv6Address
from pathlib import Path
from struct import pack
from zlib import crc32

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "mii"))
from frames import ALL, GLOBAL, LEAD, LINK, LOCAL, PEER_MAC, ROUTER, SERVERS, checksum

A = PEER_MAC
B = bytes.fromhex("020000000043")
C = bytes.fromhex("020000000044")
CLIENT = IPv6Address("2001:db8:99::80").packed
SECONDARY = IPv6Address("fe80::3").packed
NONCE = bytes.fromhex("0102030405060708")
SINGLE, DIRECT, OTHER, SHARED, MIXED = range(5)
S, O, R = 0x40, 0x20, 0x80


@dataclass(frozen=True)
class Case:
    # Stimulus: NDP type, MAC option (None if absent), flags of the change.
    msg: str
    mac: bytes | None
    flags: int
    # Expected state before the next lookup.
    new_mac: bytes
    stale: bool
    router: bool = True
    # First NA is solicited unless provisional is specified.
    provisional: bool = False
    # Change before the first lookup of the learned entry.
    early: bool = False
    topology: int = SINGLE
    # Number of client frames, e.g. 2 epochs x 4 associations.
    goal: int = 2
    # Additional unrelated messages during initial resolution.
    unknown: bool = False
    server: bool = False
    # A new multicast resolution must precede further off-link polls.
    resolve: bool = False
    host_again: bool = False
    incomplete_retry: bool = False


CASES = {
    "confirmed-move": Case("NA", B, R | O, B, True, server=True, goal=3),
    "provisional-move": Case(
        "NA", B, R | O, B, True, provisional=True, server=True, goal=3
    ),
    "confirmed-no-override": Case("NA", B, R, A, True, early=True),
    "provisional-no-override": Case("NA", B, R, A, True, provisional=True, early=True),
    "no-override-router-clear": Case("NA", B, 0, A, True),
    "no-override-solicited": Case("NA", B, R | S, A, True),
    "router-same-address": Case("NA", A, O, A, False, router=False, resolve=True),
    "router-no-option": Case("NA", None, O, A, False, router=False, resolve=True),
    "host-again": Case(
        "NA", None, O, A, False, router=False, resolve=True, host_again=True
    ),
    "retry-without-option": Case(
        "NA", None, O, A, False, router=False, resolve=True, incomplete_retry=True
    ),
    "mixed-role": Case(
        "NA", None, O, A, False, router=False, topology=MIXED, resolve=True, goal=4
    ),
    "direct-host": Case("NA", B, O, B, True, router=False, topology=DIRECT),
    "solicitation": Case("NS", B, 0, B, True),
    "solicitation-same": Case("NS", A, 0, A, False),
    "solicitation-no-option": Case("NS", None, 0, A, False),
    "solicited-move": Case("NA", B, R | S | O, B, False),
    "solicited-same": Case("NA", A, R | S, A, False, provisional=True, early=True),
    "solicited-no-option": Case(
        "NA", None, R | S, A, False, provisional=True, early=True
    ),
    "unsolicited-same": Case("NA", A, R | O, A, True, provisional=True, early=True),
    "unsolicited-no-option": Case("NA", None, R, A, False),
    "no-creation": Case("NA", B, R | O, B, True, unknown=True),
    "other-resolution": Case("NA", B, R | O, B, True, topology=OTHER, goal=4),
    "four-move": Case("NA", B, R | O, B, True, topology=SHARED, goal=8),
    "four-router-clear": Case(
        "NA", None, 0, A, False, router=False, topology=SHARED, goal=8, resolve=True
    ),
}


def packet(mac, eth, src, dst, proto, hop, payload):
    idx = 2 if proto == 58 else 6
    value = checksum(src, dst, proto, payload)
    payload = payload[:idx] + pack("!H", value or 65535) + payload[idx + 2 :]
    header = pack("!IHBB", 6 << 28, len(payload), proto, hop) + src + dst
    body = eth + mac + b"\x86\xdd" + header + payload
    return LEAD + body + pack("<I", crc32(body))


def advertisement(mac, flags, target=ROUTER):
    dst, eth = (LINK, LOCAL) if flags & S else (ALL, bytes.fromhex("333300000001"))
    data = bytes([136, 0, 0, 0, flags, 0, 0, 0]) + target
    if mac is not None:
        data += b"\x02\x01" + mac
    return packet(mac or A, eth, target, dst, 58, 255, data)


def solicitation(mac, src=ROUTER):
    data = b"\x87" + bytes(7) + LINK
    if mac is not None:
        data += b"\x01\x01" + mac
    return packet(mac or B, LOCAL, src, LINK, 58, 255, data)


def vectors(case):
    vec = [b""] * 9
    vec[0] = advertisement(A, R | O if case.provisional else R | S | O)
    vec[1] = (
        advertisement(case.mac, case.flags)
        if case.msg == "NA"
        else solicitation(case.mac)
    )
    if case.resolve:
        vec[2] = advertisement(B, R | S | O)
    if case.incomplete_retry:
        vec[8] = advertisement(None, R | S)
    if case.host_again:
        vec[2] = advertisement(A, S | O)
        vec[7] = advertisement(B, R | O)
    if case.topology == OTHER:
        vec[2] = advertisement(C, S | O, SECONDARY)
    if case.server:
        request = pack("!HHHH", 49152, 123, 56, 0) + b"\x23" + bytes(39) + NONCE
        vec[3] = packet(B, LOCAL, CLIENT, GLOBAL, 17, 64, request)
    if case.unknown:
        vec[4] = advertisement(C, R | O, SECONDARY)
        vec[5] = solicitation(C, SECONDARY)
        vec[6] = advertisement(None, R | S | O)
    return b"".join((bytes([len(raw)]) + raw).ljust(128, b"\0") for raw in vec)


def classify(raw):
    """Check all egress frames independently of the internal cache signals."""
    frame = raw[8:-4]
    assert raw[:8] == LEAD and raw[-4:] == pack("<I", crc32(frame))
    assert frame[6:14] == LOCAL + b"\x86\xdd"
    ip = frame[14:]
    src, dst, payload = ip[8:24], ip[24:40], ip[40:]
    mac = frame[:6]
    assert ip[0] >> 4 == 6 and int.from_bytes(ip[4:6], "big") == len(payload)
    assert checksum(src, dst, ip[6], payload) == 0
    if ip[6] == 58:
        assert ip[7] == 255 and src == LINK
        if payload[0] == 135:
            target = payload[8:24]
            assert target in (ROUTER, SECONDARY)
            assert mac == bytes.fromhex("3333ff") + target[-3:]
            assert dst == IPv6Address("ff02::1:ff00:0").packed[:13] + target[-3:]
            assert payload[1] == 0 and payload[4:8] == bytes(4)
            assert payload[24:] == b"\x01\x01" + LOCAL
            return "NS", target, mac
        assert dst in (ROUTER, SECONDARY) and payload[:2] == b"\x88\x00"
        assert payload[4:] == b"\x60\0\0\0" + LINK + b"\x02\x01" + LOCAL
        return "NA", dst, mac
    assert ip[6] == 17 and len(payload) == 56
    assert payload[4:6] == pack("!H", 56) and payload[6:8] != bytes(2)
    if (payload[8] & 7) == 4:
        assert src == GLOBAL and dst == CLIENT and mac == B
        assert payload[:4] == pack("!HH", 123, 49152)
        assert payload[8:10] == b"\xe4\x10" and payload[32:40] == NONCE
        return "server", dst, mac
    assert payload[2:4] == pack("!H", 123) and payload[8] == 0x23
    assert src == (GLOBAL if dst in SERVERS else LINK)
    assert mac in (A, B, C)
    return "poll", dst, mac
