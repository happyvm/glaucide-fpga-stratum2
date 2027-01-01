#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive simulated pins, then match every observed transmission to its stage."""

import csv
import hashlib
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from traffic import HERE, check_response, request

INTERVAL = 1 << 26
MARK, LINK, ADVANCE, PAUSE, RESUME = range(0x40, 0x45)
COMMANDS = {
    "boot": [],
    "link": [LINK],
    "advance": [ADVANCE],
    "pause": [PAUSE],
    "resume": [RESUME],
}


class Step(NamedTuple):
    action: str
    address: int = 0
    reply: str = ""


class Case(NamedTuple):
    name: str
    conflict: int = 2  # 0 = link-local, 1 = global, 2 = none
    trigger: str = ""


def cases():
    yield Case("clear")
    yield Case("pause")
    yield Case("ignore")
    yield Case("early", 0, "early")
    for addr, label in enumerate(("ll", "gua")):
        for kind in (
            "probe",
            "same_mac",
            "na",
            "bare",
            "group",
            "edge_probe",
            "edge_na",
        ):
            yield Case(label + "_" + kind, addr, kind)


def steps(case):
    yield Step("boot", 0, "arp")
    for i in (0, 1):
        yield Step("ntp", i)
    if case.name in ("pause", "early"):
        yield Step("pause")
        yield Step("link")
        if case.name == "early":
            yield Step("probe")
        yield Step("resume", 0, "ns")
    else:
        yield Step("link", 0, "ns")
    for addr in (0, 1):
        if addr:
            # While GUA is tentative, LL already has service.
            yield Step("ntp", 0, "ntp")
            yield Step("echo", 0, "echo")
            yield Step("probe", 0, "na")
        for i in range(addr, 2):
            for kind in ("ntp", "echo", "lookup"):
                yield Step(kind, i)
        yield Step("ntp", 2, "ntp")
        if case.name == "ignore":
            for kind in ("other", "low_hop", "slla", "solicited", "group_solicited"):
                yield Step(kind, addr)
        if addr == case.conflict:
            if case.trigger != "early":
                yield Step(case.trigger, addr)
            if not case.trigger.startswith("edge_"):
                yield Step("advance")
            break
        yield Step("advance", addr + 1, "ns" if not addr else "")
    for i in (0, 1):
        if i < case.conflict:
            yield Step("probe", i, "na")
            yield Step("ntp", i, "ntp")
            yield Step("echo", i, "echo")
        else:
            for kind in ("lookup", "ntp", "echo"):
                yield Step(kind, i)
    yield Step("ntp", 2, "ntp")


def stimulus(plan):
    stream = []
    for tag, step in enumerate(plan):
        stream.append(MARK)
        if step.action in COMMANDS:
            stream.extend(COMMANDS[step.action])
        else:
            if step.action.startswith("edge_"):
                stream.append(ADVANCE)
            for octet in request(step.action.removeprefix("edge_"), step.address, tag):
                stream.extend((16 | (octet & 15), 16 | (octet >> 4)))
        stream.extend([0] * 800)
    return "".join(f"{word:02x}\n" for word in stream)


def check(lines, case, plan, margin):
    def events(key):
        return [s.split()[1:] for s in lines if s.startswith(key + " ")]

    ((end, active, conflict, skips),) = [list(map(int, r)) for r in events("END")]
    assert active == (1 << case.conflict) - 1 and conflict == (
        (1 << case.conflict) & 3
    ), (case, active, conflict)
    step_times = {int(tag): int(t) for tag, t, _ in events("STEP")}
    assert list(step_times) == list(range(len(plan)))
    step_times[len(plan)] = end
    rx = {int(tag): int(t) for tag, t in events("RX")}
    assert list(rx) == [i for i, s in enumerate(plan) if s.action not in COMMANDS]
    assert all(step_times[i] < t < step_times[i + 1] for i, t in rx.items())
    ((link,),) = events("LINK")
    holds = events("HOLD")
    assert [int(r[1]) for r in holds] == (
        [1, 0] if case.name in ("pause", "early") else []
    )
    frames = events("FRAME")
    expected = [i for i, s in enumerate(plan) if s.reply]
    assert [int(row[0]) for row in frames] == expected, (
        case,
        expected,
        [r[0] for r in frames],
    )
    departures = []
    for key, sfd, raw in frames:
        tag = int(key)
        at = int(sfd)
        step = plan[tag]
        wire = bytes.fromhex(raw)
        assert (
            rx.get(tag, step_times[tag])
            < at
            < at + (len(wire) - 8) * 80 + 40
            < step_times[tag + 1]
        )
        check_response(wire, step.reply, step.address, tag)
        if step.reply == "ns":
            assert at > int(link)
            if holds:
                assert at > int(holds[-1][0])
            departures.append((tag, at))
    assert len(departures) == min(case.conflict + 1, 2)
    acks = [tuple(map(int, r)) for r in events("ACK")]
    assert len(acks) == len(departures)
    for (tag, sfd), (ret, ack) in zip(departures, acks, strict=True):
        assert tag == ret and sfd < ack < sfd + 400
    active_events = [tuple(map(int, r)) for r in events("ACTIVE")]
    jumps = [tuple(map(int, r)) for r in events("SKIP")]
    finishes = [tuple(map(int, r)) for r in events("FINISH")]
    assert len(active_events) == case.conflict
    assert len(finishes) == len(jumps) == len(acks)
    assert skips == sum(r[-1] for r in jumps)
    deferral = 0
    for (tag, t, flags), (skip_at, timeout, n), (_, ack) in zip(
        finishes, jumps, acks, strict=True
    ):
        limit = ack + INTERVAL * 20
        if plan[tag].action.startswith("edge_"):
            assert rx[tag] < limit < t and flags == conflict
            deferral = (t - limit) // 20
        else:
            assert plan[tag].action == "advance" and t == limit
        assert skip_at == ack + 20 * timeout + 10
        assert n > 0 and n % 2 == 0 and 0 <= INTERVAL - margin - timeout - n <= 1
    assert finishes[-1][-1] == conflict
    for i, (tag, t, mask) in enumerate(active_events):
        assert mask == (1 << (i + 1)) - 1 and finishes[i] == (tag, t - 20, 0)
    counts = Counter((step.reply, step.address) for step in plan)
    return (
        case.name,
        len(rx),
        len(frames),
        counts["ntp", 2],
        counts["ntp", 0],
        counts["ntp", 1],
        *(r[1] for r in departures),
        *([0] * (2 - len(departures))),
        *(r[1] for r in active_events),
        *([0] * (2 - len(active_events))),
        active,
        conflict,
        margin,
        deferral,
    )


def run(job):
    work, case, margin = job
    plan = list(steps(case))
    folder = work / f"{case.name}-{margin}"
    folder.mkdir(exist_ok=True)
    data = stimulus(plan)
    (folder / "mii.hex").write_text(data)
    command = [
        work / "obj/Vdad_tb",
        f"+words={len(data.splitlines())}",
        f"+margin={margin}",
    ]
    log = folder / "trace.log"
    with log.open("w") as stream:
        result = subprocess.run(
            command,
            cwd=folder,
            stdout=stream,
            stderr=subprocess.STDOUT,
            timeout=60,
            check=False,
        )
    if result.returncode:
        raise RuntimeError(f"simulation error in {log}")
    return check(log.read_text().splitlines(), case, plan, margin)


def main(work, tops):
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "profile",
            "sha256",
            "case",
            "rx",
            "tx",
            "ntp4",
            "ntp_ll",
            "ntp_gua",
            "ns_ll_ns",
            "ns_gua_ns",
            "ready_ll_ns",
            "ready_gua_ns",
            "active",
            "conflict",
            "margin_net",
            "extra_net",
        ]
    )
    baseline = {}
    for profile, top in zip(("compact", "sfd"), tops):
        folder = work.resolve() / profile
        digest = hashlib.sha256(top.read_bytes()).hexdigest()
        subprocess.run(["bash", HERE / "build.sh", top, folder], check=True)
        with ThreadPoolExecutor(4) as pool:
            jobs = [(folder, case, margin) for case in cases() for margin in (340, 380)]
            pairs = pool.map(run, jobs)
            for a, b in zip(pairs, pairs, strict=True):
                assert a[:-2] == b[:-2], (a, b)
                for row in (a, b):
                    assert row == baseline.setdefault((row[0], row[-2]), row)
                    writer.writerow((profile, digest, *row))


if __name__ == "__main__":
    if not __debug__ or len(sys.argv) not in (3, 4):
        raise SystemExit("python3 -B run.py WORK COMPACT [SFD] with assertions enabled")
    main(Path(sys.argv[1]), [Path(p) for p in sys.argv[2:]])
