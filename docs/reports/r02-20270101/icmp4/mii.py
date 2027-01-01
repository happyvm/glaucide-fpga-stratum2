#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline IPv4 error paths at the MII pins of the two split France tops."""
import argparse
import csv
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "network-20261230/ip"))
import check as ip

SRC, DST = ip.HOSTS[4]
ERRORS = {"protocol": (3, 2), "port": (3, 3), "parameter": (12, 0)}
RATE = 5_000_000


def udp(data=b"", *, sport=21000, dport=124, zero=False):
    return ip.udp.UdpDatagram(sport, dport, data).build(SRC, DST, zero_checksum=zero)


def batch(*cases):
    return [ip.guard(4, 101, 0), *cases, ip.guard(4, 102, 1)]


@dataclass(frozen=True)
class Error(ip.Case):
    pointer: int = 0


def error(name, packet, kind="port", pointer=0):
    return Error(name, packet, response=kind, pointer=pointer)


def scenarios():
    # Keep historical vectors and expected outputs in N01 intact.
    old = {c.name: c for name, group in ip.scenarios() if name.startswith("v4_")
           for c in group if c.role == "probe"}
    yield "options", batch(
        old["lsrr"], old["ssrr"], old["echo_source_route"],
        error("closed_options", old["closed_options"].packet), old["echo_options"])
    for name, pointer in [("length_zero", 21), ("length_one", 21), ("length_missing", 23),
                          ("overrun", 24), ("after_eol", 21)]:
        yield name, batch(error(name, old[name].packet, "parameter", pointer))

    body = bytes(range(1, 34))
    other = ip.v4(body, 253, df=False, tos=0xab, ttl=17)
    last_option = ip.v4(body, 253, options=bytes([1])*39 + bytes([30]))
    yield "last", batch(error("missing_ihl15", last_option, "parameter", 59))
    pad = ip.v4(udp(body), options=bytes.fromhex("01 01 00 00 00 00 00 00 00 00 00 ff"))
    yield "pad", batch(error("after_padding", pad, "parameter", 31))
    invalid = bytes.fromhex("01 1e 01 00")
    closed = udp(body)
    bad = ip.flip(closed, len(closed)-1)
    echo = ip.icmp.IcmpEcho(8, 123, 7, b"0123456789abcdef").build()
    notice = b"\x03\x03" + bytes(6) + ip.v4(udp(dport=123))
    notice = notice[:2] + ip.csum.internet_checksum(notice).to_bytes(2, "big") + notice[4:]
    assert ip.csum.verify(notice)
    yield "suppression", batch(
        ip.Case("icmp_error", ip.v4(notice, 1)),
        ip.Case("malformed_icmp", ip.v4(notice, 1, options=invalid)),
        ip.Case("malformed_echo", ip.v4(echo, 1, options=invalid)),
        ip.Case("malformed_bad_udp", ip.v4(bad, options=invalid)),
        ip.Case("malformed_bad_ip", ip.flip(ip.v4(closed, options=invalid), 10)),
        ip.Case("malformed_short", ip.v4(body[:7], 253, options=invalid)),
        ip.Case("source_route", ip.v4(body, 253, options=bytes.fromhex("83 03 04 00"))),
        error("tlv_in_unknown", ip.v4(body, 253, options=invalid), "parameter", 22),
        ip.Case("limited_port", ip.v4(closed)))
    ttl_zero = ip.v4(body, 253, ttl=0)
    yield "ttl", batch(ip.Case("bad_ttl_checksum", ip.flip(ttl_zero, 10)),
                       error("ttl_zero", ttl_zero, "protocol"))
    yield "ingress", batch(
        ip.Case("bad_fcs", other), ip.Case("truncated", other[:-1]),
        ip.Case("bad_ip", ip.flip(other, 10)),
        ip.Case("first_fragment", ip.v4(body[:32], 253, df=False, mf=True)),
        ip.Case("later_fragment", ip.v4(body, 253, df=False, frag_offset=1)),
        ip.Case("short_quote", ip.v4(body[:7], 253)),
        error("unknown", other, "protocol"), ip.Case("limited_port", ip.v4(closed)))
    yield "addresses", batch(
        ip.Case("link_broadcast", other),
        ip.Case("directed_dst", ip.ipv4.IPv4Packet(SRC, SRC[:3]+b"\xff", 253, body).build()),
        ip.Case("all_hosts", ip.ipv4.IPv4Packet(SRC, bytes([255])*4, 253, body).build()),
        ip.Case("directed_src", ip.ipv4.IPv4Packet(SRC[:3]+b"\xff", DST, 253, body).build()),
        ip.Case("unspecified_src", ip.ipv4.IPv4Packet(bytes(4), DST, 253, body).build()),
        ip.Case("multicast_src", ip.ipv4.IPv4Packet(bytes([224, 0, 0, 1]), DST, 253, body).build()),
        error("ihl15", ip.v4(body[:8], 253, options=b"\x01"*39+b"\0"), "protocol"))
    yield "lengths", batch(
        ip.Case("bad_udp", ip.v4(bad)), ip.Case("bad_udp_fcs", ip.v4(closed)),
        ip.Case("truncated_udp", ip.v4(closed)[:-1]),
        ip.Case("udp_short", ip.v4(udp(zero=True)[:7])),
        ip.Case("length_seven", ip.v4(udp()[:4]+b"\0\x07\0\0")),
        ip.Case("length_gt_ip", ip.v4(udp(body, zero=True)[:-1])),
        ip.Case("length_lt_ip", ip.v4(udp(body, zero=True)+b"\0")),
        error("omitted_checksum", ip.v4(udp(body, zero=True))),
        ip.Case("limited_protocol", other))
    yield "listen", batch(
        ip.Case("ntp_short", ip.v4(udp(dport=123))),
        ip.Case("upstream_low", ip.v4(udp(body, sport=123, dport=49152))),
        ip.Case("upstream_high", ip.v4(udp(body, sport=123, dport=65535))),
        error("below_ephemeral", ip.v4(udp(body, sport=123, dport=49151))))
    maximum = ip.v4(udp(bytes(range(256))*5+bytes(range(192)), dport=65535))
    assert len(maximum) == 1500
    yield "maximum", batch(
        ip.Case("bad_last_octet", ip.flip(maximum, len(maximum)-1)),
        error("closed_ephemeral", maximum),
        ip.Case("limited_parameter", old["after_eol"].packet))
    yield "minimum", batch(error("eight", ip.v4(udp())), ip.Case("limited", ip.v4(udp())))
    # Four minimum-size frames. Their last words are 1156 NET cycles apart.
    for name, early in [("expiry_minus_one", True), ("expiry", False)]:
        packet = ip.v4(udp())
        yield name, batch(error("first", packet), ip.Case("limited", packet),
                          ip.Case("early", packet) if early else error("on_time", packet),
                          error("later", packet) if early else ip.Case("limited_again", packet))


def symbols(case):
    dest = ip.eth.BROADCAST if case.name == "link_broadcast" else ip.replay.BOARD
    raw = ip.eth.EthFrame(dest, ip.replay.CLIENT, ip.eth.ETHERTYPE_IPV4, case.packet).build(pad=True)
    if case.name == "eight":
        # A nonzero Ethernet pad must not enter the UDP checksum or ICMP quote.
        assert len(raw) == 60 and len(case.packet) == 28
        raw = raw[:42] + bytes(range(1, 19))
    wire = ip.csum.append_fcs(raw)
    if case.name in ("bad_fcs", "bad_udp_fcs"):
        wire = ip.flip(wire, len(wire)-1)
    return [16 | ((b >> n) & 15) for b in ip.score.PREAMBLE + wire for n in (0, 4)]


def simulate(folder, name, cases, before):
    folder.mkdir()
    with (folder/"mii.hex").open("w") as stream:
        stream.write("00\n"*1500)
        for c in cases:
            stream.writelines(f"{x:02x}\n" for x in symbols(c))
            stream.write("00\n"*(24 + (3100 if len(c.packet) > 1232 else 410)))
    cmd = ["vvp", "-n", "../sim", "+li=0", "+ticks=3000000"]
    if not before and name.startswith("expiry"):
        cmd.append(f"+remaining={1155 + int(name == 'expiry_minus_one')}")
    with (folder/"mii.log").open("w") as log:
        subprocess.run(cmd, cwd=folder, stdout=log, stderr=subprocess.STDOUT,
                       check=True, timeout=120)


def reception(cases, ev):
    # Compare every sampled RX symbol, including the two deliberately wrong FCS.
    samples = iter(ev["RX"])
    for case in cases:
        data = symbols(case)
        start, first = next(samples)
        assert first == data[0]
        for i, value in enumerate(data[1:]+[0], 1):
            assert next(samples) == (start+40*i, value), case.name
        yield start + 15*40, start + 40*len(data)
    assert next(samples, None) is None


def check_error(case, wire, identity):
    assert identity == 0
    eth = ip.eth.EthFrame.parse(wire[:-4])
    assert (eth.src, eth.dst, eth.ethertype) == (ip.replay.BOARD, ip.replay.CLIENT, ip.eth.ETHERTYPE_IPV4)
    pkt = ip.ipv4.IPv4Packet.parse(eth.payload)
    assert (pkt.src, pkt.dst, pkt.ttl, pkt.proto) == (DST, SRC, 64, 1)
    assert not pkt.options and not pkt.is_fragment
    data = pkt.payload
    assert len(eth.payload) == 20+len(data) and ip.csum.verify(data)
    assert data[:2] == bytes(ERRORS[case.response])
    assert data[4:8] == bytes([case.pointer, 0, 0, 0])
    quote = 4*(case.packet[0] & 15)+8
    assert len(data) == 8+quote and data[8:] == case.packet[:quote]
    return len(data)-8


def inspect(folder, name, cases, before):
    ev = ip.score._events((folder/"mii.log").read_text().splitlines())
    rx = list(reception(cases, ev))
    tx = ip.transport(ev)
    assert tx[0][1] < rx[0][0] and not ev["CANCEL"]
    assert len(ev["DEC"]) == len(ev["T3"]) == 2
    assert all(t < rx[0][0] for t, in ev["EPOCH"])
    assert len(ev["RATE4"]) == sum(c.response in ERRORS for c in cases)
    boundary = ""
    if not before and name.startswith("expiry"):
        (jump, skip), = ev["SKIP4"]
        (first, _), (second, _) = ev["RATE4"]
        early = int(name == "expiry_minus_one")
        headers = [r[0] for r in ev["IP"][1:-1]]
        assert headers == [headers[0]+i*1156*20 for i in range(4)]
        assert first < jump == headers[1]+10 and jump < headers[2] < second
        assert (headers[2]-first) % 20 == 0
        boundary = (headers[2]-first)//20 + skip
        assert boundary == RATE-early
        assert second-headers[2+early] == first-headers[0] > 0
        starts = [t for t, in ev["START4"] if headers[0] <= t <= headers[-1]]
        assert starts == [headers[0], headers[2+early]]
    else:
        assert not ev["SKIP4"]
    serial = 1  # ARP on boot
    for i, (case, (t, end)) in enumerate(zip(cases, rx, strict=True)):
        stop = rx[i+1][0] if i+1 < len(rx) else ev["FINAL"][0][0]
        loads = [e for e in ev["RATE4"] if t < e[0] < stop]
        assert len(loads) == int(case.response in ERRORS), (name, case.name, loads)
        quote, admitted, latency = 0, "", ""
        sent = serial < len(tx) and tx[serial][0] < stop
        assert sent == (case.response != "silent"), (name, case.name, sent)
        if sent:
            sfd, _, wire = tx[serial]
            assert end <= sfd
            commit, _, identity = ev["COMMIT"][serial]
            if loads:
                (at, count), = loads
                (start,), = [e for e in ev["START4"] if t < e[0] < at]
                (last,), = [e for e in ev["LAST4"] if t < e[0] < at]
                assert start < last == at-20 and end <= last < at < commit < sfd
                assert count == RATE-1
                admitted = at-t
                quote = check_error(case, wire, identity)
            else:
                assert ip.reply(case, 4, wire, identity, ev["CAP"][serial][-1]) == (case.response, 0)
            latency = sfd-t
            serial += 1
        boundary_case = case.name in ("early", "on_time")
        yield (name, case.name, case.response, getattr(case, "pointer", "-"), quote,
               boundary if boundary_case else "", admitted, latency)
    assert serial == len(tx)


def run(root, work, recheck, jobs, before):
    inputs = HERE.parent/"ipv4" if before else HERE
    pins = dict(line.split()[::-1] for line in (inputs/"inputs.sha256").read_text().splitlines())
    for profile, path in [("compact", "rtl/arty_top.v"), ("sfd", "synth/rtl/arty_top.v")]:
        top = root / path
        assert sha256(top.read_bytes()).hexdigest() == pins[path]
        folder = work / profile
        if not recheck:
            debug = [HERE.parents[3] / f"rtl/hdl/arty_debug_{k}.v"
                     for k in ("load", "sfd", "peers", "samples", "uart")]
            sources = [] if before else ["-s", "error4_watch", HERE/"timer.sv"]
            ip.build(top, folder, sources + (debug if profile == "sfd" else []))
            (folder/"top.sha256").write_text(pins[path])
            with ThreadPoolExecutor(max_workers=jobs) as pool:
                tasks = [pool.submit(simulate, folder/name, name, cases, before) for name, cases in scenarios()]
                for task in tasks:
                    task.result()
        assert (folder/"top.sha256").read_text() == pins[path]
        for name, cases in scenarios():
            if before:
                cases = [ip.Case(c.name, c.packet) if isinstance(c, Error) else c for c in cases]
            for row in inspect(folder/name, name, cases, before):
                yield profile, *row


if __name__ == "__main__":
    if not __debug__:
        sys.exit("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tops", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--recheck", action="store_true")
    parser.add_argument("--before", action="store_true", help="use historical IPv4 tops and expect no errors")
    parser.add_argument("--jobs", type=int, default=4)
    args = parser.parse_args()
    rows = list(run(args.tops.resolve(), args.work.resolve(), args.recheck, args.jobs, args.before))
    assert len(rows) == 200
    assert [r[1:] for r in rows if r[0] == "compact"] == [r[1:] for r in rows if r[0] == "sfd"]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow("profile batch case response pointer quote_bytes boundary_net rx_admit_ns rx_tx_sfd_ns".split())
    writer.writerows(rows)
