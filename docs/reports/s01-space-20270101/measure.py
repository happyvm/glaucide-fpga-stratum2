#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check every returned address and every transition to full in both tops."""

import csv
import runpy
import sys
from bisect import bisect_left
from collections import defaultdict
from pathlib import Path

from replay import HERE, cases

sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
from check import inspect, read, require

base = runpy.run_path(str(HERE.parent / "store-20261231" / "budget.py"))
TX, SYS, NET = base["TX_NS"], base["SYS_NS"], 20
residual, feedback = base["AFTER"], base["FEEDBACK"]
sizes = (1, 16, 380, 645)


def bound(n):
    # For one credit, stop at the input handshake. For a longer prefix
    # include all its downstream work and allow an extra partial frame.
    ticks = residual + feedback + 1
    if n > 1:
        ticks += 8 * n + (1 + (n + 15) // 16) * (base["FRAME"] + feedback)
    return base["PUBLISH_NS"] + ticks * TX + 3 * SYS


store = bound(1) + (residual + feedback) * TX + SYS
bridge = store + 4 * SYS + 4 * NET
limits = [bound(n) for n in sizes]


def longest(edges, start):
    first = None
    worst = 0
    for t, stalled in edges:
        require(bool(stalled) == (first is None), "unexpected transition", t)
        if stalled:
            first = t
        else:
            worst = max(worst, t - max(first, start))
            first = None
    require(first is None, "unresolved stall")
    return worst


def analyse(case, lines):
    name, _, delay, due, phase, _ = case
    inspect(lines, case)
    ev = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        ev[tag].append(tuple(map(int, values)))
    start = ev["CONTINUOUS"][0][0]
    ret = []
    for i, ((r, pos), (s, end)) in enumerate(
        zip(ev["READ"], ev["RETURN"], strict=True)
    ):
        require(
            pos == i % 2048
            and end == (i + 1) % 2048
            and s == 5 + ((r - 5) // SYS + 3) * SYS,
            name,
            r,
            s,
            pos,
            end,
        )
        ret.append(s)
    require(len(ev["SENT"]) == len(ret), name, "FCS to store")
    require(
        all(16 <= n <= 380 for _, n in ev["LENGTH"])
        and sum(n for _, n in ev["LENGTH"]) == len(ret),
        name,
        "words",
    )
    stall = longest(ev["SYS"], start)
    ef = longest(ev["EF"], start)
    require(stall <= store and ef <= bridge, name, "stall", stall, ef)
    full = [t for t, _ in ev["FILLED"] if t >= start]
    samples = [row for row in ev["SAMPLE"] if row[0] >= start]

    def elapsed(t):
        first = bisect_left(ret, t)
        require(first + 645 <= len(ret), name, "incomplete prefix", t)
        times = [ret[first + n - 1] - t for n in sizes]
        require(all(v <= b for v, b in zip(times, limits)), name, t, times)
        return times

    # Maximum replacement under a continued refusal with no new grants
    # until the next opening. Do not extrapolate actual traffic after take.
    openings = {tick: (before, mask) for tick, before, mask in ev["OPEN"]}
    done = {tick for tick, _, _, finished, _, _ in ev["FLOW"] if finished}
    points = []
    for t, depth, suffix, pending in samples:
        tick = (t - 495) // NET
        require(t == 495 + NET * tick and openings[tick][0] == pending, name, "phase")
        mask = openings[tick][1]
        last = int(tick in done)
        require(not mask & 2 and pending >= last, name, "profile")
        cap = (
            20
            + last
            + (pending - last) * 380
            + sum(
                size
                for bit, size in [(16, 16), (4, 380), (8, 380), (1, 24)]
                if mask & bit
            )
        )
        k = 828 if depth <= 22 and suffix <= 196 else 645
        frames = 1 + min(depth, (k + 15) // 16)
        budget = (
            base["PUBLISH_NS"]
            + (residual + feedback + 1 + 8 * k + frames * (base["FRAME"] + feedback))
            * TX
            + 3 * SYS
        )
        measured = ret[bisect_left(ret, t) + k - 1] - t
        require(k <= 1024 - suffix and measured <= budget < 16384 * NET, name, "window")
        points.append(
            (
                name,
                t,
                depth,
                suffix,
                pending,
                tick,
                mask,
                last,
                cap,
                k,
                budget,
                measured,
                max(0, k - cap),
                *elapsed(t),
            )
        )
    times = [elapsed(t) for t in full] + [list(p[-4:]) for p in points]
    maxima = [max(col) for col in zip(*times)] if times else [""] * 4
    return (
        name,
        delay,
        due,
        phase,
        len(ret),
        len(full),
        len(samples),
        len(ev["COOKIE"]),
        stall,
        ef,
        *maxima,
    ), points


def detail(lines, out):
    ev = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        ev[tag].append(tuple(map(int, values)))
    (sample,) = [row for row in ev["SAMPLE"] if row[1] == 22]
    t, depth, suffix, pending = sample
    (opening,) = [
        tick for tick, _, _, used, d in ev["STATE"] if d == depth and used == 1024
    ]
    require(
        (opening, 0, 28, 0, 0, 0) in ev["FLOW"] and not pending and suffix == 4,
        "opening",
    )
    take = min(n for (n,) in ev["TAKE"] if n > opening)
    stop = t + NET * (take - opening)
    lengths = [(n, v) for n, v in ev["LENGTH"] if opening <= n < take]
    require([v for _, v in lengths] == [16, 16, 23], "frame sizes")

    def during(tag):
        return [(at, flag) for at, flag in ev[tag] if t <= at < stop]

    credits = [at for at, _ in during("RETURN")]
    free = [at for at, b in during("EF") if not b]
    sys = [at for at, b in during("SYS") if not b]
    require(
        len(credits) == len(free) == 55 and len(during("FILLED")) == 55, "credit count"
    )
    require(
        sys == [c + SYS for c in credits] and free == [c + 100 for c in credits],
        "propagation",
    )
    ends = {}
    count = 0
    for tick, n in lengths:
        count += n
        ends[count] = tick
        require(free[count - 1] == t + (tick - opening) * NET, "terminal")
    require(free[-1] + NET == stop, "admission")
    sent = [s for (s,) in ev["SENT"] if t <= s < stop]
    require(len(sent) == len(free), "writes")
    require(
        (
            all(r <= s <= r + NET for r, s in zip(free, sent, strict=True))
            and [at for at, b in during("EF") if b]
            == [t] + [s + NET for s in sent[:-1]]
        ),
        "NET slots",
    )
    blocked = sum(r - s for (s, _), r in zip(during("EF")[::2], free, strict=True))
    require(blocked == 21280, "full duration")
    with (out / "edge.csv").open("w", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "word",
                "return_ns",
                "store_accept_ns",
                "ef_ready_ns",
                "transfer_ns",
                "end_net",
            ]
        )
        for i, (r, s, f) in enumerate(zip(credits, sys, free, strict=True), 1):
            writer.writerow([i, r - t, s - t, f - t, sent[i - 1] - t, ends.get(i, "")])
    print(
        "edge_last opening, take, wait_ns, EF blocked_ns",
        opening,
        take,
        stop - t,
        blocked,
    )


def main(compact, sfd, out):
    out.mkdir()
    rows = []
    samples = []
    for case in cases():
        name = case[0]
        lines = read(compact / "suite", name)
        require(lines == read(sfd / "suite", name), name, "profile mismatch")
        row, points = analyse(case, lines)
        if name == "edge_last":
            detail(lines, out)
        rows.append(row)
        samples.extend(points)
    require(
        any(p[0] == "edge_last" and p[2] == 22 for p in samples),
        "missing 22 entry case",
    )
    columns = [f"return_{n}_ns" for n in sizes]

    def write(file, header, data):
        with (out / file).open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows([header + columns, *data])

    write(
        "cases.csv",
        [
            "name",
            "hold_ns",
            "timer_net",
            "phase_ns",
            "words",
            "filled",
            "samples",
            "cookie_only_sys",
            "store_ns",
            "ef_ns",
        ],
        rows,
    )
    write(
        "open.csv",
        [
            "name",
            "time_ns",
            "depth",
            "suffix",
            "pending",
            "tick",
            "mask",
            "finished",
            "max_writes",
            "k",
            "bound_ns",
            "return_k_ns",
            "guaranteed_free",
        ],
        samples,
    )
    print(
        "openings with guaranteed room under continued refusal",
        sum(p[12] > 0 for p in samples),
    )
    print(
        "profiles identical, cases",
        len(rows),
        "continuous from reset",
        sum(not r[1] for r in rows),
    )
    print(
        "words, full transitions, openings, cookie only cycles",
        *(sum(r[i] for r in rows) for i in range(4, 8)),
    )
    print("ns: stall SYS, stall NET, returns", *sizes)
    print("bounds", store, bridge, *limits)
    print("maxima", *(max(r[i] or 0 for r in rows) for i in range(8, 14)))
    print(
        "full, SYS or EF stalls without hold",
        sum(bool(r[5] or r[6] or r[8] or r[9]) for r in rows if not r[1]),
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
