#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline ICMPv6 contention on the simulated MII pins."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-access-20270101"))
import cases

gen = cases.gen
base = gen.packet


def packet(out, token, i):
    if token != "tiny6":
        return base(out, token, i)
    src, dst = gen.LINK_LOCAL
    udp = gen.udp.UdpDatagram(45000 + i, 124, b"").build(src, dst)
    gen.send(
        out, gen.eth.ETHERTYPE_IPV6, gen.ipv6.IPv6Packet(src, dst, 17, udp).build()
    )


gen.packet = packet


def jobs():
    for phase in (1, 19):
        for series in (0, 770):
            for token in ("tiny6", "error6"):
                for nd in (0, 1):
                    burst = ["nd", "short6"] if nd else ["short6", "nd"]
                    plan = (
                        ["learn"]
                        + ["nd"] * series
                        + ["signed6"] * 32
                        + burst
                        + [token]
                        + burst * 2
                        + ["signed6"] * 8
                    )
                    yield f"p{phase}-{series}-{token}-{nd}", plan, -1, phase


if __name__ == "__main__":
    dest = Path(sys.argv[1]).resolve()
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(lambda job: cases.run(dest, job), jobs()):
            print(name, flush=True)
