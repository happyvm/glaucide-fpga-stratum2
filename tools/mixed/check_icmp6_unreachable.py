# SPDX-License-Identifier: Apache-2.0
"""Replay IPv6 UDP quotes and competing control frames on split-clock RTL."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from tools.golden import csum, ipv6, udp

ROOT = Path(__file__).resolve().parents[2]
SRC = ipv6.addr("2001:db8:abcd:123:ffff:1:8765:4321")
DST = ipv6.addr("2001:db8:4567:89ab:fedc:ba98:0:101")


def words(packet):
    """Pack FrameWord32 with the first wire byte in the high lane."""
    for pos in range(0, len(packet), 4):
        part = packet[pos:pos + 4]
        data = int.from_bytes(part.ljust(4, b"\x00"), "big")
        keep = (0xf << (4 - len(part))) & 0xf
        last = pos + 4 >= len(packet)
        yield (data << 6) | (keep << 2) | (last << 1)


def write_vectors(stream):
    for fragment in (b"", bytes.fromhex("11000000abcdef01")):
        # 1280 bytes including outer IPv6, ICMPv6, quoted IPv6 and quoted UDP.
        limit = 1280 - 40 - 8 - 40 - len(fragment) - 8
        for size in (0, 1, 2, 3, 4, 17, 119, *range(limit - 2, limit + 4), 1400):
            payload = bytes((37 * i + size) & 255 for i in range(size))
            datagram = udp.UdpDatagram(51966, 124, payload).build(SRC, DST)
            ip = ipv6.IPv6Packet(SRC, DST, 44 if fragment else 17, fragment + datagram,
                                 hop_limit=33, traffic_class=0xab, flow_label=0x12345).build()
            error = bytes.fromhex("0104000000000000") + ip[:1280 - 40 - 8]
            pseudo = csum.pseudo_header_v6(DST, SRC, 58, len(error))
            check = csum.upper_layer_checksum(pseudo, error)
            reply = error[:2] + check.to_bytes(2, "big") + error[4:]
            print(SRC.hex(), DST.hex(), ip[:8].hex(), fragment.hex() or "0",
                  len(datagram), len(reply), file=stream)
            for word in (*words(datagram), *words(reply)):
                print(f"{word:x}", file=stream)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verilog", type=Path, help="split-clock arty_top.v")
    rtl = parser.parse_args().verilog.resolve()
    with tempfile.TemporaryDirectory() as work:
        with (Path(work) / "errors.txt").open("w") as stream:
            write_vectors(stream)
        subprocess.run(["iverilog", "-g2012", "-s", "icmp6_unreachable_tb", "-o", "test.vvp",
                        rtl, ROOT / "rtl/hdl/tests/icmp6_unreachable_tb.sv"], cwd=work, check=True)
        subprocess.run(["vvp", "test.vvp"], cwd=work, timeout=30, check=True)
