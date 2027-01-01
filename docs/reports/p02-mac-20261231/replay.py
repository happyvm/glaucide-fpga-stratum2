#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check grants, MII nibbles, CRC, rollback and feedback at all 40 TX phases."""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from bench import compile_tb
from packets import ABORT, POLL, UDP, packet, vectors


def inspect(output, case, phase, targets=None):
    events = []
    bursts = []
    previous = -2000
    resets = 0
    for line in output.splitlines():
        if "$finish called" in line:
            continue
        tag, t, *args = line.split()
        t = int(t)
        if tag == "RESET":
            if case == "tailreset":
                stamps = [e[2] for e in events if e[0] == "T" and e[2] >> 64]
                if len(stamps) != 1 or not bursts:
                    raise ValueError("missing interrupted frame")
                pins = bursts[-1][1]
                sent = next(i for i in UDP if packet(i)[3] == stamps[0] >> 64)
                image = packet(sent)[2]
                expected = [v for byte in image for v in (byte & 15, byte >> 4)]
                if pins != expected[: len(pins)] or not (
                    16 < len(pins) < len(expected)
                ):
                    raise ValueError(
                        ("wrong prefix at reset", sent, len(pins), len(expected))
                    )
                bursts.clear()
                previous = -2000
            elif case != "restart" or bursts or not any(e[0] == "C" for e in events):
                raise ValueError("reset must follow a commit and precede MII output")
            events.clear()
            resets += 1
        elif tag == "D":
            if t - previous != 40:
                if t - previous < 25 * 40:
                    raise ValueError("IFG")
                bursts.append((t, []))
            bursts[-1][1].append(int(args[0], 16))
            previous = t
        else:
            events.append(
                (
                    tag,
                    t,
                    int(args[0], 16 if tag in ("C", "S", "T") else 10)
                    if args
                    else None,
                )
            )

    def select(*tags):
        return [e for e in events if e[0] in tags]

    def ids(tag):
        return [value for _, _, value in select(tag)]

    frames = ids("E")
    if resets != (case in ("restart", "tailreset")) or sorted(frames) != list(
        range(40)
    ):
        raise ValueError("Ethernet grant count")
    if sorted(ids("I")) != list(range(40)) or len(select("F")) != 40:
        raise ValueError("source and FCS counts")
    for lane in range(5):
        seq = list(range(8 * lane, 8 * (lane + 1)))
        if [i for i in frames if i // 8 == lane] != seq:
            raise ValueError("source order")
    for f, lanes in [("4", (1, 2)), ("6", (3, 4))]:
        if ids("A" + f) != [i for i in frames if i // 8 in lanes]:
            raise ValueError("IP grant order")
    terms = select("C", "R")
    if len(terms) != 40:
        raise ValueError("commit count")
    accepted = []
    for i, (tag, t, value), (_, start, _), (_, finish, _) in zip(
        frames, terms, select("E"), select("F"), strict=True
    ):
        if not start < finish < t or (tag == "R") != (i in ABORT):
            raise ValueError(("rollback", i))
        if tag == "C":
            if value != packet(i)[3]:
                raise ValueError(("cookie", i))
            accepted.append((i, t))
    short = 0
    expected = []
    lead = []
    for (i, t), (start, pins), (_, sfd, capture), (status, done, _) in zip(
        accepted, bursts, select("S"), select("O", "B"), strict=True
    ):
        if not t < start < sfd < done or len(pins) % 2:
            raise ValueError(("chronology", i))
        actual = bytes(lo + 16 * hi for lo, hi in zip(pins[::2], pins[1::2]))
        image = packet(i, targets)[2]
        expired = case == "expired" and i in UDP - POLL
        if expired:
            if (
                status != "B"
                or len(actual) > 9
                or len(actual) < 8
                or actual != image[: len(actual)]
            ):
                raise ValueError(("expiry", i, len(actual)))
            short += 1
        else:
            if status != "O" or actual != image:
                raise ValueError(("MII", i, len(actual), done - start, len(pins)))
            expected.append(
                (done, packet(i)[3] << 64 | capture, start + 40 * (len(pins) - 1))
            )
    for (done, word, end), (_, t, stamp) in zip(expected, select("T"), strict=True):
        lead.append(end - t)
        if t <= done or stamp != word:
            raise ValueError(("feedback", t))
    (stalled,) = ids("END")
    if not stalled:
        raise ValueError("missing stamp backpressure")
    return (
        case,
        phase,
        len(frames),
        len(accepted),
        len(ABORT),
        short,
        len(expected),
        len(select("T")),
        stalled,
        min(lead),
        max(lead),
    )


def main(top, work):
    compile_tb(top, work)
    if (work / "compile.log").stat().st_size:
        raise ValueError(work / "compile.log")
    vectors(work)
    classic = work / "classic"
    classic.mkdir()
    targets = {}

    def run(job):
        case, phase = job
        file = work / f"{case}-{phase}.log"
        with file.open("w") as stream:
            subprocess.run(
                ["vvp", str((work / "mac").resolve()), f"+phase={phase}", "+" + case],
                cwd=classic if case == "classic" else work,
                stdout=stream,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=60,
            )
        return inspect(
            file.read_text(), case, phase, targets if case == "classic" else None
        )

    # Centre the classic time window using a separate phase-zero run.
    # This exercises the admission decision, not an accuracy measurement.
    run(("normal", 0))
    lines = (work / "normal-0.log").read_text().splitlines()
    order = [
        int(r.split()[2])
        for r in lines
        if r.startswith("E ") and int(r.split()[2]) not in ABORT
    ]
    times = [int(r.split()[2], 16) for r in lines if r.startswith("S ")]
    targets.update(
        {i: t + 86 for i, t in zip(order, times, strict=True) if i in UDP - POLL}
    )
    vectors(classic, targets)
    print(
        "case,phase_ns,grants,commits,rewinds,expired,complete,stamps,stamp_wait_sys,min_stamp_lead_ns,max_stamp_lead_ns"
    )
    with ThreadPoolExecutor(6) as pool:
        for row in pool.map(
            run,
            [
                (k, i)
                for i in range(40)
                for k in ("normal", "classic", "expired", "restart", "tailreset")
            ],
        ):
            print(*row, sep=",", flush=True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
