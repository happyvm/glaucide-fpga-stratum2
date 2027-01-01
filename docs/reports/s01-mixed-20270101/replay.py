#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline input streams for the MII pins of the simulated top."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
import traffic as gen

base_packet = gen.packet


def packet(out, token, i):
    if token == "nd":
        src, dst = gen.LINK_LOCAL
        req = gen.icmpv6.NeighborSolicitation(dst)
        gen.send(
            out,
            gen.eth.ETHERTYPE_IPV6,
            gen.ipv6.IPv6Packet(
                src, dst, 58, req.build(src, dst), hop_limit=255
            ).build(),
        )
    elif token.startswith("echo"):
        family = token[4]
        n = int(token[6:])
        if family == "4":
            req = gen.icmp.IcmpEcho(8, 0x1234, i, bytes(n)).build()
            gen.send(
                out,
                gen.eth.ETHERTYPE_IPV4,
                gen.ipv4.IPv4Packet(gen.REMOTE, gen.LOCAL, 1, req).build(),
            )
        else:
            src, dst = gen.LINK_LOCAL
            req = gen.icmpv6.Icmpv6Echo(128, 0x1234, i, bytes(n)).build(src, dst)
            gen.send(
                out,
                gen.eth.ETHERTYPE_IPV6,
                gen.ipv6.IPv6Packet(src, dst, 58, req).build(),
            )
    else:
        base_packet(out, token, i)


gen.packet = packet


def jobs():
    # Keep one NTP request between consecutive echoes. All clocks run
    # continuously and the real client timers retain their reset state.
    for phase in range(1, 41):
        # Four residues near the MTU, short packets and intermediate sizes.
        a, b = phase % 4, (phase // 4) % 4
        plan = [
            "learn",
            f"echo4_{18 + a}",
            f"echo6_{b}",
            f"echo4_{340 + a}",
            "ntp4",
            f"echo6_{671 + b}",
            "ntp6",
            f"echo4_{1472 - a}",
            "ntp4",
            f"echo6_{1452 - b}",
            "ntp6",
        ]
        yield f"line{phase}", plan, phase
    for n in (530, 600, 700, 770):
        for j, phase in enumerate((1, 5, 15, 28, 40)):
            a = j % 4
            f, g = ("4", "6") if j % 2 == 0 else ("6", "4")
            plan = ["learn"] + ["nd"] * n
            for index in range(6):
                family = f if index % 2 == 0 else g
                maximum = 1472 if family == "4" else 1452
                cut = (a + index) % 4
                if index == 3:
                    cut += 512
                if index == 4:
                    cut += 850
                plan.extend([f"echo{family}_{maximum - cut}", f"ntp{family}"])
            yield f"queue{n}_{phase}", plan, phase


def task(args):
    root, case = args
    name, plan, phase = case
    gen.run(root / "obj/Vroute_top_tb", root / "suite" / name, plan, phase=phase)
    return name


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as pool:
        for name in pool.map(
            task,
            ((Path(root).resolve(), case) for root in sys.argv[1:] for case in jobs()),
        ):
            print(name)
