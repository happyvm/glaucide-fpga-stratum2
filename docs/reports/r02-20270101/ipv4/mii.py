#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""R02 local IPv4 delivery. Read and write simulation files only."""
import argparse
import csv
from hashlib import sha256
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "network-20261230/ip"))
import check as ip


def batch(mode, opts):
    src, dst = ip.HOSTS[4]
    # BoardFrance uses a /24. Check a literal address, not the RTL formula.
    assert dst == bytes([192, 168, 0, 250])
    broadcast = bytes([192, 168, 0, 255])
    cases = [ip.guard(4, 101, 0)]
    for index, (ttl, source, bad) in enumerate([
        (1, src, False), (64, broadcast, False), (0, src, False),
        (0, broadcast, False), (0, src, True), (64, src, False),
    ], 1):
        if mode == "echo":
            proto, channel = 1, "icmp"
            data = ip.icmp.IcmpEcho(8, 123, 7, b"0123456789abcdef").build()
        else:
            proto, channel = 17, "udp"
            body = ip.ntp.NtpPacket(poll=6, precision=-24, xmit_ts=ip.NONCE+index).build()
            signed = body + ip.replay.signature(body, int(mode == "cmac"))
            data = ip.udp.UdpDatagram(ip.PORT+index, 123, signed).build(source, dst)
            ip.udp.UdpDatagram.parse(source, dst, data)
        packet = ip.ipv4.IPv4Packet(source, dst, proto, data, ttl=ttl, options=opts).build()
        assert ip.ipv4.IPv4Packet.parse(packet).payload == data
        if bad:
            cases.append(ip.Case("bad_checksum", ip.flip(packet, 10)))
        elif source == broadcast:
            cases.append(ip.Case(f"broadcast_ttl{ttl}", packet))
        else:
            cases.append(ip.Case(f"local_ttl{ttl}", packet, channel, mode))
    return cases + [ip.guard(4, 102, 1)]


def inspect(folder, batch_id, cases, recheck):
    if not recheck:
        ip.simulate(folder, batch_id, cases)
    events = ip.score._events((folder/f"{batch_id}.log").read_text().splitlines())
    return events, list(ip.inspect(batch_id, cases, events))


def compare_n01(folder, recheck):
    # Compare every output column, including RX-to-TX SFD delay.
    with (Path(ip.__file__).parent / "results.csv").open() as stream:
        reference = [list(row.values()) for row in csv.DictReader(stream)
                     if row["family"] == "4"]
    actual = []
    for name, cases in ip.scenarios():
        if name.startswith("v4_"):
            _, rows = inspect(folder, name, cases, recheck)
            actual.extend([str(x) for x in row] for row in rows)
    assert len(reference) == 79 and actual == reference


def run(root, work, recheck):
    pins = dict(line.split()[::-1] for line in (HERE/"inputs.sha256").read_text().splitlines())
    for profile, path in [("compact", "rtl/arty_top.v"), ("sfd", "synth/rtl/arty_top.v")]:
        top = root / path
        assert sha256(top.read_bytes()).hexdigest() == pins[path]
        folder = work / profile
        if not recheck:
            debug = [HERE.parents[3] / f"rtl/hdl/arty_debug_{k}.v"
                     for k in ("load", "sfd", "peers", "samples", "uart")]
            ip.build(top, folder, debug if profile == "sfd" else ())
            (folder/"top.sha256").write_text(pins[path])
        else:
            assert (folder/"top.sha256").read_text() == pins[path]
        for mode in ("ntp", "cmac", "echo"):
            for options in (b"", bytes.fromhex("01 01 01 00")):
                batch_id = f"{mode}_ihl{5 + len(options)//4}"
                cases = batch(mode, options)
                # N01 verifies every RX and TX frame, FCS, timestamps, CMAC,
                # IP decision and the absence of unexpected transmissions.
                ev, rows = inspect(folder, batch_id, cases, recheck)
                delays = [r[-1] for r in rows if r[3].startswith("local_ttl")]
                assert len(delays) == 3 and len(set(delays)) == 1 and delays[0] > 0
                tx = iter(list(ip.score._wire(ev["TX"], True))[1:])  # initial ARP
                for c, row in zip(cases, rows, strict=True):
                    out_ttl = ""
                    if c.response != "silent":
                        _, _, raw = next(tx)
                        out_ttl = ip.ipv4.IPv4Packet.parse(raw[14:-4]).ttl
                        assert out_ttl == 64
                    yield profile, batch_id, c.name, c.packet[8], row[8], row[10], out_ttl, row[-1]
                assert next(tx, None) is None
        if profile == "compact":
            compare_n01(folder, recheck)


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tops", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--recheck", action="store_true")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("profile batch case rx_ttl admission response tx_ttl rx_tx_sfd_ns".split())
    rows = list(run(args.tops.resolve(), args.work.resolve(), args.recheck))
    assert len(rows) == 96
    assert [r[1:] for r in rows[:48]] == [r[1:] for r in rows[48:]]
    writer.writerows(rows)
