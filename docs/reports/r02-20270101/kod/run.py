#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive only simulated pins and the explicitly enumerated bench controls."""

import io
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
from zlib import crc32

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "s01-mixed-20270101"))
from replay import gen


@lru_cache(maxsize=2)
def boot(nd):
    return gen.stream(["learn", 2300] + ["nd"] * nd)


def target(events):
    result = []
    for line in events.splitlines():
        if line.startswith("WIRE "):
            _, time, raw = line.split()
            f = bytes.fromhex(raw)
            assert f[:8] == b"\x55" * 7 + b"\xd5" and crc32(f[8:-4]) == int.from_bytes(
                f[-4:], "little"
            )
            if f[20:22] != b"\x08\x00" or f[31] != 17:
                continue
            assert len(f) == 102
            ip = gen.ipv4.IPv4Packet.parse(f[22:-4])
            udp = gen.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
            p = gen.ntp.NtpPacket.parse(udp.payload)
            assert udp.dport == 123 and p.mode == 3 and ip.src == gen.LOCAL
            result.append((int(time), ip.dst, udp.sport, p.xmit_ts, p.poll))
    return result


def response(dest, port, nonce, code):
    packet = gen.ntp.NtpPacket(
        li=3, mode=4, poll=6, ref_id=code.encode(), orig_ts=nonce
    ).build()
    body = gen.udp.UdpDatagram(123, port, packet).build(dest, gen.LOCAL)
    out = io.StringIO()
    gen.send(
        out,
        gen.eth.ETHERTYPE_IPV4,
        gen.ipv4.IPv4Packet(dest, gen.LOCAL, 17, body).build(),
    )
    return out.getvalue()


def simulate(root, case, seed):
    name, phase, pair, code, loss = case
    dest = root / "cases" / name
    dest.mkdir(parents=True)
    data = boot(0 if not code else 770)
    due = 2 * data.count("\n") - 550
    run = 0
    if code:
        run = 1 if code == "RATE" else 2
        data += response(*seed, "INIT")
        data += response(*seed, code)
    (dest / "mii.hex").write_text(data)
    args = [
        root / "obj/Vroute_top_tb",
        f"+due={due}",
        f"+phase={phase}",
        "+delay=0",
        f"+except={loss}",
        f"+test={run}",
        f"+words={data.count(chr(10))}",
        f"+tail={1190000 if loss else 40000}",
    ]
    if pair:
        args.append("+pair")
    with (dest / "events").open("w") as stream:
        subprocess.run(
            args,
            cwd=dest,
            stdout=stream,
            stderr=subprocess.STDOUT,
            check=True,
            timeout=240,
        )
    return (dest / "events").read_text()


def jobs():
    for ph in [8, 19]:
        for pair in [True, False]:
            for code in ["DENY", "RSTR", "RATE"]:
                for loss in ([0, 2, 3] if pair else [0, 2]) if code == "RATE" else [0]:
                    yield (
                        f"{ph}-{'pair' if pair else 'solo'}-{code}-{loss}",
                        ph,
                        pair,
                        code,
                        loss,
                    )


def main(root):
    seeds = {}
    for ph in [8, 19]:
        for pair in [True, False]:
            name = f"seed-{ph}-{int(pair)}"
            trial = simulate(root, (name, ph, pair, "", 0), None)
            seeds[ph, pair] = target(trial)[0][1:4]
    with ThreadPoolExecutor(4) as pool:
        for case in pool.map(lambda job: simulate(root, job, seeds[job[1:3]]), jobs()):
            print(len(target(case)), flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
