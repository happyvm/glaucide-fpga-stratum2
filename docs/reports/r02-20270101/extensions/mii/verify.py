#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive simulated MII pins only. Check both RX paths and every NTP output byte."""

import csv
import io
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "entrelacement/delayed"))
from cases_mii import gen, signature
from measure import read_trace, wires

PROFILES = ("compact", "sfd", "plain")
PORT = 45000
T1 = 0x3210FEDCA9807654


class Case(NamedTuple):
    name: str
    tail: bytes = b""
    signed: bool = False
    valid: bool = True


def field(size, kind=0xEEEE):
    return struct.pack(">HH", kind, size) + bytes(size - 4)


def cases(v6):
    mtu = 1452 if v6 else 1472
    comp = field(28, 0x2005)
    yield Case("clear48")
    yield Case("clear24", field(24), valid=False)
    yield Case("clear28", field(28))
    yield Case("clear36", field(36))
    yield Case("clear16_28", field(16) + field(28))
    yield Case("clear28_24", field(28) + field(24), valid=False)
    yield Case("clear_compensated", comp)
    yield Case("clear_mtu", field(16) + field(mtu - 64))
    yield Case("signed68", signed=True)
    for size in (12, 16, 20, 24, 28):
        yield Case(f"signed{size}", field(size), True, size >= 16)
    yield Case("signed16_28", field(16) + field(28), True)
    yield Case("signed_comp_first", comp + field(16), True, False)
    yield Case("signed_comp_middle", field(16) + comp + field(16), True, False)
    yield Case("signed_comp_last", field(16) + comp, True, False)
    yield Case("signed_opaque", field(32)[:4] + comp, True)
    yield Case("signed_mtu", field(16) + field(mtu - 84), True)


def sum16(data):
    assert len(data) % 2 == 0
    return sum(word for (word,) in struct.iter_unpack(">H", data)) % 65535


def stimulus(batch, v6):
    src, dst = gen.LINK_LOCAL if v6 else (gen.REMOTE, gen.LOCAL)
    kind, packet = (
        (gen.eth.ETHERTYPE_IPV6, gen.ipv6.IPv6Packet)
        if v6
        else (gen.eth.ETHERTYPE_IPV4, gen.ipv4.IPv4Packet)
    )
    out = io.StringIO()
    queries = []
    for i, case in enumerate(batch):
        hdr = gen.ntp.NtpPacket(vn=4, poll=6, precision=-24, xmit_ts=T1 + i).build()
        msg = hdr + case.tail
        msg += signature(msg, 1) if case.signed else b""
        udp = gen.udp.UdpDatagram(PORT + i, 123, msg).build(src, dst)
        if case.name == "clear_compensated":
            # Update T1 after computing the checksum. Compensate in the final word.
            updated = (
                msg[:40] + (T1 + 65536).to_bytes(8, "big") + msg[48:-2] + b"\xff\xfe"
            )
            assert sum16(msg) == sum16(updated) and msg != updated
            msg = updated
            udp = udp[:8] + msg
        assert sum16(src + dst + struct.pack(">HH", len(udp), 17) + udp) == 0
        queries.append(msg)
        out.write("00\n" * 1500)
        gen.send(out, kind, packet(src, dst, 17, udp).build())
    return out.getvalue(), queries


def check_frame(frame, v6, i, query, signed, pair):
    src, dst = gen.LINK_LOCAL if v6 else (gen.REMOTE, gen.LOCAL)
    assert frame[:12] == gen.CLIENT + gen.BOARD
    ip = frame[14:]
    if v6:
        assert frame[12:14] == b"\x86\xdd" and ip[0] >> 4 == 6 and ip[6] == 17
        assert ip[8:40] == dst + src and int.from_bytes(ip[4:6], "big") == len(ip) - 40
        udp = ip[40:]
    else:
        assert frame[12:14] == b"\x08\x00" and ip[0] == 0x45 and ip[9] == 17
        assert ip[12:20] == dst + src and int.from_bytes(ip[2:4], "big") == len(ip)
        assert sum16(ip[:20]) == 0
        udp = ip[20:]
    assert udp[:6] == struct.pack(">HHH", 123, PORT + i, len(udp))
    assert udp[6:8] != bytes(2)
    assert sum16(dst + src + struct.pack(">HH", len(udp), 17) + udp) == 0
    port, t2, t3 = pair
    assert int(port) == PORT + i and 0 < int(t2, 16) < int(t3, 16)
    # Cold clock, LI=3, VN=4, server, stratum 16, poll=6, precision=-24.
    expected = (
        bytes.fromhex("e41006e8") + bytes(20) + query[40:48] + bytes.fromhex(t2 + t3)
    )
    if signed:
        expected += signature(expected, 1)
    assert udp[8:] == expected and len(expected) <= len(query)
    return len(expected)


def run(job):
    work, profile, v6, case = job
    folder = work / profile / f"{6 if v6 else 4}-{case.name}"
    folder.mkdir(exist_ok=True)
    mixed = profile != "plain"
    batch = [case, Case("control")]
    if mixed:
        batch.append(Case("signed_control", signed=True))
    data, queries = stimulus(batch, v6)
    words = len(data.splitlines())
    (folder / "mii.hex").write_text(data)
    with (folder / "trace.log").open("w") as log:
        subprocess.run(
            [folder.parent / "obj/Vcalendar_tb", f"+words={words}"],
            cwd=folder,
            stdout=log,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=30,
        )
    t = read_trace(folder / "trace.log")
    assert t["RESULT"] == [[str(words)]]
    result = check(t, profile, v6, batch, queries)
    if case.name == "signed16" and mixed:
        # Change only the monitor transcript. Both wrong branch and wrong T3
        # must fail even though all wire bytes and their checksums are intact.
        for key, col, wrong in (("RX", 2, "0"), ("PAIR", 2, "000000000009ffff")):
            bad = [row.copy() for row in t[key]]
            assert bad[0][col] != wrong
            bad[0][col] = wrong
            try:
                check({**t, key: bad}, profile, v6, batch, queries)
            except AssertionError:
                continue
            raise AssertionError(f"undetected {key} mismatch")
    return result


def check(t, profile, v6, batch, queries):
    mixed = profile != "plain"
    paths = []
    for i, req in enumerate(batch):
        clear = not req.signed and req.valid and (not mixed or not req.tail)
        verify = mixed and req.signed and req.valid
        paths.append([str(PORT + i), str(int(clear)), str(int(verify))])
    assert t["RX"] == paths, (profile, v6, batch[0].name, t["RX"], paths)
    packets = wires(t["WIRE"])
    assert t["SLOT"] == [[str(stamp), "0"] for stamp in packets]
    frames = [p for p in packets.values() if p[12:14] != b"\x08\x06"]
    accepted = [
        i for i, (_, clear, verify) in enumerate(paths) if "1" in (clear, verify)
    ]
    assert len(frames) == len(t["PAIR"]) == len(accepted), (profile, v6, batch[0].name)
    sizes = [0] * len(batch)
    for i, frame, pair in zip(accepted, frames, t["PAIR"], strict=True):
        sizes[i] = check_frame(frame, v6, i, queries[i], batch[i].signed, pair)
    assert sizes[1:] == ([48, 68] if mixed else [48])
    return (
        profile,
        6 if v6 else 4,
        batch[0].name,
        len(queries[0]),
        *paths[0][1:],
        sizes[0],
        len(batch) - 1,
    )


def main(work):
    jobs = [
        (work, p, v6, c) for p in PROFILES for v6 in (False, True) for c in cases(v6)
    ]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        (
            "profile",
            "ip",
            "case",
            "request_bytes",
            "plain",
            "verify",
            "reply_bytes",
            "controls",
        )
    )
    with ThreadPoolExecutor(6) as pool:
        for row in pool.map(run, jobs):
            writer.writerow(row)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable Python assertions")
    main(Path(sys.argv[1]).resolve())
