#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare both generated channel implementations at the simulated MII pins."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from tools.golden import csum, eth, ipv4, ipv6, ntp, udp
from tools.mixed.check_server_cmac import KEYS, mac

TB = Path(__file__).resolve().parents[2] / "rtl/hdl/tests/arty_channels_tb.sv"
BOARD = eth.mac("02:4e:54:50:00:01")
CLIENT = eth.mac("02:00:00:00:00:02")
PREAMBLE = b"\x55" * 7 + b"\xd5"
ADDRESSES = {
    4: (bytes([192, 0, 2, 2]), bytes([192, 0, 2, 10])),
    6: (ipv6.addr("2001:db8:0:1::2"), ipv6.addr("2001:db8:0:1::50:1")),
}


def stimulus(path):
    expected = {}
    with path.open("w") as out:
        for i, (version, key) in enumerate([(4, 0), (6, 1), (6, 0), (4, 1024)]):
            src, dst = ADDRESSES[version]
            payload = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=0x123456789ABC0000 + i).build()
            if key:
                payload += key.to_bytes(4, "big") + mac(payload, key)
            expected[payload[40:48]] = (version, key)
            segment = udp.UdpDatagram(40000, 123, payload).build(src, dst)
            if version == 4:
                ip = ipv4.IPv4Packet(src, dst, ipv4.PROTO_UDP, segment)
                kind = eth.ETHERTYPE_IPV4
            else:
                ip = ipv6.IPv6Packet(src, dst, ipv6.NH_UDP, segment)
                kind = eth.ETHERTYPE_IPV6
            frame = eth.EthFrame(BOARD, CLIENT, kind, ip.build()).build(pad=True)
            for byte in PREAMBLE + csum.append_fcs(frame):
                out.write(f"{16 | (byte & 15):x}\n{16 | (byte >> 4):x}\n")
            out.write("00\n" * 24)
    return expected


def simulate(generator, directory, stock):
    keys = directory / "public.keys"
    keys.write_text("".join(f"{i} AES128 HEX:{k}\n" for i, k in KEYS.items()))
    args = [generator, directory, "--with-client", "--native32", "--split-clocks",
            f"--cmac-server-keys={keys}"]
    if stock:
        args.append("--stock-channels")
    subprocess.run(args, check=True)
    subprocess.run(["iverilog", "-g2012", "-s", "arty_channels_tb", "-o", "sim",
                    "arty_top.v", TB], cwd=directory, check=True)
    log = subprocess.check_output(["vvp", "sim"], cwd=directory, text=True, timeout=180)
    if "ERROR:" in log:
        raise ValueError(f"RTL assertion failed\n{log[:800]}")
    trace = []
    for line in log.splitlines():
        if line.startswith("TX "):
            _, cycle, nibble = line.split()
            trace.append((int(cycle), int(nibble, 16)))
    return trace


def check_replies(trace, expected):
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
        if frame.dst != CLIENT:  # upstream neighbour resolution
            continue
        version = {eth.ETHERTYPE_IPV4: 4, eth.ETHERTYPE_IPV6: 6}[frame.ethertype]
        ip = (ipv4.IPv4Packet if version == 4 else ipv6.IPv6Packet).parse(frame.payload)
        segment = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        reply = segment.payload
        family, key = expected.pop(reply[24:32])
        if (family != version or (ip.dst, ip.src) != ADDRESSES[family]
                or (segment.sport, segment.dport) != (123, 40000) or reply[0] & 7 != 4):
            raise ValueError("unexpected IP, UDP or NTP reply header")
        tag = key.to_bytes(4, "big") + mac(reply[:48], key) if key else b""
        if len(reply) != 48 + len(tag) or reply[48:] != tag:
            raise ValueError("bad reply length, key ID or CMAC")
    if expected:
        raise ValueError(f"missing replies for {list(expected.values())}")


def run(generator):
    with tempfile.TemporaryDirectory() as work:
        directory = Path(work)
        expected = stimulus(directory / "mii.hex")
        reference = simulate(generator, directory, True)
        stock = (directory / "arty_top.v").read_bytes()
        candidate = simulate(generator, directory, False)
        if stock == (directory / "arty_top.v").read_bytes():
            raise ValueError("the generator emitted the same RTL for both channel options")
        if candidate != reference:
            raise ValueError("TX cycle or data mismatch against TxHDL")
        check_replies(candidate, expected)
        print(f"PASS: {len(candidate)} identical MII nibbles and cycles, "
              "four NTP replies, IPv4/IPv6 plain and CMAC")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("generator", type=Path)
    run(parser.parse_args().generator.resolve())
