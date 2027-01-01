#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Only write Verilator RX nibble files. No device or network operations."""

import csv
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "s01-access-20270101"))
from cases import gen, signature

MODES = ("plain4", "plain6", "signed4", "signed6")
with (HERE.parent / "leap.csv").open() as stream:
    # First frame always starts at the same RX edge, regardless of length.
    COOKIE = int(next(csv.DictReader(stream))["rx_t2"], 16)


def stimulus(mode, quick):
    v6 = mode.endswith("6")
    src, dst = gen.LINK_LOCAL if v6 else (gen.REMOTE, gen.LOCAL)
    out = io.StringIO()
    for i in range(3):
        lookup = i == 2 or (quick and i == 1)
        out.write("00\n" * 1500)
        header = gen.ntp.NtpPacket(
            poll=6,
            precision=-24,
            xmit_ts=10000 + i,
            orig_ts=COOKIE if lookup else 0,
            recv_ts=20000 + i if lookup else 0,
        ).build()
        body = header + signature(header, 1) if mode.startswith("signed") else header
        datagram = gen.udp.UdpDatagram(45000 + i, 123, body).build(src, dst)
        if v6:
            gen.send(
                out,
                gen.eth.ETHERTYPE_IPV6,
                gen.ipv6.IPv6Packet(src, dst, 17, datagram).build(),
            )
        else:
            gen.send(
                out,
                gen.eth.ETHERTYPE_IPV4,
                gen.ipv4.IPv4Packet(src, dst, 17, datagram).build(),
            )
    return out.getvalue()


if __name__ == "__main__":
    data = stimulus(sys.argv[1], sys.argv[2] == "control")
    Path("mii.hex").write_text(data)
    print(data.count("\n") // 3)
