#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check NS feedback at the simulated MII pins with the real dual-clock store."""

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
PINS = HERE.parents[2] / "r02-20270101/entrelacement/delayed"
sys.path[:0] = [str(ROOT), str(HERE.parents[1] / "mii"), str(PINS)]
from frames import ALL, GLOBAL, LINK, LOCAL, ROUTER
from measure import wires

from tools.golden import csum, eth, icmpv6, ipv6


def build(src, dst, message):
    body = message.build(src, dst)
    packet = ipv6.IPv6Packet(src, dst, 58, body, hop_limit=255)
    frame = eth.EthFrame(
        ipv6.multicast_mac(dst), LOCAL, eth.ETHERTYPE_IPV6, packet.build()
    )
    return frame.build()


def frames():
    # 72 frames traverse the 64-slot descriptor queue and 1024-word store.
    for i in range(24):
        target = GLOBAL if i % 2 else LINK
        yield build(
            target,
            ALL,
            icmpv6.NeighborAdvertisement(target, solicited=False, options=[(2, LOCAL)]),
        )
        dad = build(
            bytes(16), ipv6.solicited_node(target), icmpv6.NeighborSolicitation(target)
        )
        resolver = build(
            LINK,
            ipv6.solicited_node(ROUTER),
            icmpv6.NeighborSolicitation(ROUTER, [(1, LOCAL)]),
        )
        # Exercise both polarities of nd_sfd for each NS length and address.
        yield from ((resolver, dad) if i & 2 else (dad, resolver))


def words(packets):
    for frame in packets:
        data = csum.append_fcs(frame)
        assert len(data) in (82, 90)
        for i in range(0, len(data), 4):
            chunk = data[i : i + 4]
            ctrl = 0x32 if len(chunk) == 2 else 0x3C
            yield f"{int.from_bytes(chunk.ljust(4, bytes(1)), 'big') << 6 | ctrl:010x}\n"


def main(compact, sfd, work):
    if not __debug__:
        raise ValueError("enable assertions")
    packets = list(frames())
    data = list(words(packets))
    for profile, path in (("compact", compact), ("sfd", sfd)):
        folder = work / profile
        folder.mkdir(parents=True)
        (folder / "words.hex").write_text("".join(data))
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-I",
                PINS,
                "-s",
                "pins",
                "-o",
                "sim",
                path.resolve(),
                ROOT / "rtl/hdl/arty_debug_sfd.v",
                HERE / "pins.sv",
            ],
            check=True,
            cwd=folder,
            timeout=60,
        )
        for phase in (2, 8):
            log = folder / f"{phase}.log"
            with log.open("w") as stream:
                subprocess.run(
                    ["vvp", "sim", f"+words={len(data)}", f"+phase={phase}"],
                    stdout=stream,
                    stderr=subprocess.STDOUT,
                    check=True,
                    cwd=folder,
                    timeout=60,
                )
            events = {}
            for line in log.read_text().splitlines():
                label, *args = line.split()
                events.setdefault(label, []).append(args)
            assert events["DRAIN"] == [[str(len(data))]]
            sent = wires(events["WIRE"])
            assert events["SLOT"] == [[str(t), "0"] for t in sent]
            assert list(sent.values()) == packets
            due = []
            kinds = set()
            for t, frame in sent.items():
                if frame[54] == 135:
                    # Three SYS edges after the high SFD nibble at TX.
                    due.append([str(t + (5 - t) % 10 + 20), str((len(due) + 1) % 2)])
                    kinds.add((len(frame), frame[62:78], due[-1][1]))
            assert len(kinds) == 6 and events["NS"] == due and len(due) == 48
            print(
                profile,
                phase,
                "frames",
                len(sent),
                "words",
                len(data),
                "toggles",
                len(due),
                "delay_ns",
                (5 - phase) % 10 + 20,
            )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
