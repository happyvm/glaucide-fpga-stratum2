#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local pin-level stimulus and tracing for reservation boundaries."""

import runpy
import sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-mixed-20270101"))
from replay import gen

fixture = HERE.parent / "xleave-20261230"
sys.path.append(str(fixture))
signature = runpy.run_path(str(fixture / "replay.py"))["signature"]
base = gen.packet


@lru_cache(maxsize=256)
def signed(i):
    header = gen.ntp.NtpPacket(poll=6, precision=-24, xmit_ts=10000 + i).build()
    return header + signature(header, 1)


def packet(out, token, i):
    if token not in ("signed4", "signed6"):
        return base(out, token, i)
    v6 = token.endswith("6")
    src, dst = gen.LINK_LOCAL if v6 else (gen.REMOTE, gen.LOCAL)
    datagram = gen.udp.UdpDatagram(45000 + i, 123, signed(i)).build(src, dst)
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


gen.packet = packet


def run(root, case):
    name, plan, due, phase = case
    gen.run(
        root / "obj/Vroute_top_tb", root / "suite" / name, plan, due=due, phase=phase
    )
    return name


profiles = {"ntp4": 94, "ntp6": 114, "signed4": 114, "signed6": 134}
targets = {"arp": 16, "short4": 4, "short6": 8, "poll": 1}


def jobs():
    for t, size in profiles.items():
        for other in targets:
            for nd, count in [(770, 96), (0, 96), (770, 16), (770, 384)]:
                if count not in (96, 384) and other not in ("arp", "short6"):
                    continue
                pre = ["learn"] + ["nd"] * nd + [t] * 50
                due = -1
                if other == "poll":
                    due = 3000 + 336 + nd * 440 + 50 * (size + 20) * 4
                else:
                    pre.append(other)
                yield f"{t}-{other}-{nd}-{count}", pre + [t] * count, due, 8

    # Shift the echo into the transient before the PHY queue reaches steady state.
    yield (
        "signed4-short4-770-119",
        ["learn"] + ["nd"] * 770 + ["signed4"] * 27 + ["short4"] + ["signed4"] * 119,
        -1,
        8,
    )
    for other in ("arp", "short6"):
        # Let the first poll expire naturally during the hold.
        yield (
            f"signed6-{other}-770-151",
            ["learn", 590000]
            + ["nd"] * 770
            + ["signed6"] * 50
            + [other]
            + ["signed6"] * 151,
            -1,
            8,
        )


if __name__ == "__main__":
    from concurrent.futures import ThreadPoolExecutor
    from functools import partial

    with ThreadPoolExecutor(6) as pool:
        for name in pool.map(partial(run, Path(sys.argv[1]).resolve()), jobs()):
            print(name, flush=True)
