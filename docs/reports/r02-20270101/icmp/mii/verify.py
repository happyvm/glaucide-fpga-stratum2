#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline functional simulation from MII pins to ICMP diagnostics and back to NTP."""

import argparse
import csv
import hashlib
import struct
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IP = HERE.parents[2] / "network-20261230" / "ip"
sys.path.insert(0, str(IP))
import check as corpus

from tools.golden import csum, ipv4, ipv6, ntp, udp


def build(top, folder):
    folder.mkdir(parents=True)
    for name, source in [
        ("watch.sv", corpus.X / "watch.sv"),
        ("leap.sv", corpus.replay.LEAP),
    ]:
        (folder / name).write_text(
            source.read_text().replace("dut.tsfd", "dut.mii_tx.o_sfd")
        )
    debug = [
        corpus.TB.parents[1] / ("arty_debug_" + x + ".v")
        for x in ("load", "samples", "peers", "sfd", "uart")
    ]
    # Icarus requires a declaration before the first port binding. Move
    # precisely this one wire in a private copy and leave every driver intact.
    text = top.read_text()
    decl = "  wire [5:0] debug_client_rejects;\n"
    use = "  arty_top_core_client client("
    if decl in text and text.index(decl) > text.index(use):
        assert text.count(decl) == text.count(use) == 1
        moved = text.replace(decl, "").replace(use, decl + use)
        assert moved.replace(decl, "") == text.replace(decl, "")
        top = folder / "ordered.v"
        top.write_text(moved)
    modules = [
        "arty_channels_tb",
        "observe",
        "x02_watch",
        "ip_watch",
        "integrity_monitor",
        "notice_watch",
    ]
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-DGLAUCIDE_SEPARATE_PHY_RESET",
            *corpus.replay.ordinary_flags(top),
            "-DCHECK_METADATA",
            *[arg for mod in modules for arg in ("-s", mod)],
            "-o",
            "sim",
            top,
            corpus.TB,
            *debug,
            "leap.sv",
            "watch.sv",
            IP / "watch.sv",
            IP.parent / "integrity/monitor.sv",
            HERE / "notice.sv",
        ],
        cwd=folder,
        check=True,
        timeout=60,
    )


def sequences():
    """Each error stands for its quoted outbound UDP pair independently."""
    yield 4, "client", "net_unreachable", 3, 0, 0, 28
    yield 6, "server", "no_route", 1, 0, 0, 96
    yield 4, "server", "host_unreachable", 3, 1, 0, 29
    yield 6, "client", "address_unreachable", 1, 3, 0, 95
    yield 4, "client", "host_redirect", 5, 1, 0xC0A80002, 76
    yield 6, "server", "hop_limit", 3, 0, 0, 94


def make(index, ver, role, name, kind, code, info, size):
    peer, local = corpus.HOSTS[ver]
    router = peer[:-1] + b"\x01"
    remote = peer[:-1] + bytes([0x50 + index])
    server = role == "server"
    sport, dport = (123, corpus.PORT + index) if server else (50000 + index, 123)
    body = ntp.NtpPacket(
        mode=4 if server else 3,
        poll=6,
        precision=-24,
        stratum=2 if server else 0,
        orig_ts=corpus.NONCE + index if server else 0,
        xmit_ts=corpus.NONCE + 100 + index,
    ).build()
    datagram = udp.UdpDatagram(sport, dport, body).build(local, remote)
    network = ipv4.IPv4Packet if ver == 4 else ipv6.IPv6Packet
    inner = network(local, remote, 17, datagram).build()
    assert len(inner) >= size
    message = struct.pack(">BBHI", kind, code, 0, info) + inner[:size]
    pseudo = b"" if ver == 4 else csum.pseudo_header_v6(router, local, 58, len(message))
    crc = csum.internet_checksum(pseudo + message)
    data = message[:2] + struct.pack(">H", crc) + message[4:]
    assert csum.verify(pseudo + data)
    packet = network(router, local, 1 if ver == 4 else 58, data).build()
    fields = (
        kind * 256 + code,
        info,
        int.from_bytes(local, "big"),
        int.from_bytes(remote, "big"),
        (sport << 16) | dport,
    )
    return corpus.Case(name, packet, "icmp"), fields


def batches():
    cases = [corpus.guard(4, 100, 0)]
    expected = []
    counts = {4: 0, 6: 0}
    for i, params in enumerate(sequences(), 1):
        err, fields = make(i, *params)
        ver = params[0]
        counts[ver] += 1
        expected.append((ver, counts[ver], *fields))
        cases.extend([err, corpus.guard(ver, 100 + i, 0)])
    return cases, expected


def simulate(top, folder):
    build(top, folder)
    cases, _ = batches()
    corpus.simulate(folder, "notices", cases)


def inspect(folder):
    cases, expected = batches()
    ev = corpus.score._events((folder / "notices.log").read_text().splitlines())
    # Reuse the pin decoder, full TX accounting (including boot ARP) and
    # comparisons for the UDP checksum, NTP origin, status and time stamps.
    checked = list(corpus.inspect("notices", cases, ev))
    rx = list(corpus.score._wire(ev["RX"], False))
    tx = list(corpus.score._wire(ev["TX"], True))
    assert len(checked) == len(rx) == 13 and len(tx) == 8
    assert len(ev["NOTICE"]) == len(expected) == 6
    assert {row[:2] for row in sequences()} == {
        (ip, role) for ip in (4, 6) for role in ("client", "server")
    }
    for i, (params, expected_fields, notice) in enumerate(
        zip(sequences(), expected, ev["NOTICE"], strict=True)
    ):
        ver, role, name, kind, code, info, size = params
        idx = 1 + 2 * i
        timestamp, *actual = notice
        assert tuple(actual) == expected_fields, (name, actual, expected_fields)
        _, last, _ = rx[idx]
        assert last < timestamp < rx[idx + 1][0], name
        # The previous response is over before this error. The next output
        # begins only after the NTP request that follows it is fully received.
        assert tx[i + 1][1] < rx[idx][0] and tx[i + 2][0] - 15 * 40 > rx[idx + 1][1], (
            name
        )
        assert checked[idx][10] == "silent" and checked[idx + 1][10] == "ntp"
        ports = actual[-1]
        yield (
            ver,
            role,
            name,
            kind,
            code,
            f"{info:08x}",
            size,
            ports >> 16,
            ports & 65535,
            actual[1],
            timestamp - last,
            checked[idx][10],
            checked[idx + 1][10],
            checked[idx + 1][-1],
        )


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("compact", type=Path)
    parser.add_argument("sfd", type=Path)
    parser.add_argument("work", type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, mode=0o700)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "profile",
            "family",
            "role",
            "error",
            "type",
            "code",
            "info_hex",
            "quoted_bytes",
            "src_port",
            "dst_port",
            "count",
            "after_rx_end_ns",
            "tx",
            "next_reply",
            "ntp_rx_tx_sfd_ns",
        ]
    )
    for name, file in [("compact", args.compact), ("sfd", args.sfd)]:
        top = file.resolve()
        folder = work / name
        simulate(top, folder)
        rows = list(inspect(folder))
        print(
            name,
            hashlib.sha256(top.read_bytes()).hexdigest(),
            "decl_moved" if (folder / "ordered.v").exists() else "original",
            len(rows),
            "notices PASS",
            file=sys.stderr,
        )
        writer.writerows((name, *row) for row in rows)


if __name__ == "__main__":
    main()
