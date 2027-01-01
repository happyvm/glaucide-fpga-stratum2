# SPDX-License-Identifier: Apache-2.0
"""Independent, local wire images for the five input streams."""

import struct
import zlib

MAC = bytes.fromhex("024e54500001")
IP4 = bytes.fromhex("c0a800fa")
LL = bytes.fromhex("fe80000000000000004e54fffe500001")
GUA = bytes.fromhex("20010db8000000010000000000500001")
ABORT = {18, 22, 33, 37}
POLL = {16, 21}
UDP = set(range(16, 24)) | set(range(32, 40))


def checksum(data):
    s = sum(value for (value,) in struct.iter_unpack("!H", data))
    while s >> 16:
        s = (s >> 16) + (s & 65535)
    return 65535 - s


def packet(i, targets=None):
    lane = i // 8
    dstmac = bytes.fromhex("0200000010") + bytes([i])
    ip6 = lane > 2
    word = 0
    if not lane:
        payload = bytes((17 * i + j) % 256 for j in range(28))
        kind = 0x0806
        header = dstmac + struct.pack("!H", kind)
        image = payload
    else:
        dst = (
            bytes.fromhex("20010db80000000100000000000000")
            if ip6
            else bytes([192, 0, 2])
        ) + bytes([i])
        src = (GUA if i % 2 else LL) if ip6 else IP4
        if i in UDP:
            proto = 17
            poll = i in POLL
            signed = i % 4 in (1, 2) and not poll
            part = bytearray(
                (i * 73 + j * 19) % 256 for j in range(68 if signed else 48)
            )
            part[:2] = bytes([0x23 if poll else 0x24, 0 if poll else 2])
            if targets and i in targets:
                part[40:48] = targets[i].to_bytes(8, "big")
            slot = 0
            for (value,) in struct.iter_unpack("!H", dst):
                slot ^= value
            slot = (slot & 1023) ^ (slot >> 10) ^ (0x2D5 if ip6 else 0)
            if signed:
                part[48:52] = struct.pack("!I", i + 1)
                slot = 1024 + i
            cookie = part[40:48] if poll else part[32:40]
            word = ((2048 | slot if poll else slot) << 64) | int.from_bytes(
                cookie, "big"
            )
            ports = (49000 + i, 123) if poll else (123, 49000 + i)
            payload = struct.pack("!HHHH", *ports, len(part) + 8, 0) + part
            pseudo = src + dst + struct.pack("!HH", proto, len(payload))
            value = checksum(pseudo + payload) or 65535
            payload = payload[:6] + struct.pack("!H", value) + part
        else:
            proto = 58 if ip6 else 1
            payload = bytes((i * 31 + j) % 256 for j in range(24 + 4 * (i % 3)))
        size = len(payload)
        if ip6:
            kind = 0x86DD
            header = dstmac + dst + src + struct.pack("!BHB", proto, size, 64)
            image = (
                struct.pack("!IHBB", 0x60000000, size, proto, 64) + src + dst + payload
            )
        else:
            kind = 0x0800
            header = dstmac + dst + struct.pack("!BH", proto, size)
            prefix = (
                struct.pack("!HHHHBBH", 0x4500, size + 20, 0, 0x4000, 64, proto, 0)
                + src
                + dst
            )
            image = (
                prefix[:10]
                + struct.pack("!H", checksum(prefix))
                + prefix[12:]
                + payload
            )
    frame = (dstmac + MAC + struct.pack("!H", kind) + image).ljust(60, b"\0")
    wire = b"\x55" * 7 + b"\xd5" + frame + struct.pack("<I", zlib.crc32(frame))
    return header, payload, wire, word


def vectors(work, targets=None):
    with (
        (work / "headers.hex").open("w") as heads,
        (work / "words.hex").open("w") as data,
    ):
        for i in range(40):
            desc, body, _, _ = packet(i, targets)
            print(desc.hex().zfill(84), file=heads)
            for pos in range(0, 80, 4):
                last = pos + 4 == len(body)
                item = int.from_bytes(body[pos : pos + 4], "big")
                beat = (item << 6) | 60 | (last << 1) | (last and i in ABORT)
                print(f"{beat:010x}", file=data)
