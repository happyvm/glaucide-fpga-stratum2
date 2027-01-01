#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate RX availability, FIFO pressure, accepted work and MAC service."""

import csv
import sys
from bisect import bisect_left
from collections import Counter, defaultdict
from pathlib import Path

from replay import HERE, jobs

sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
from check import read, require

PERIOD = 16384


def edge(n):
    return 495 + 20 * n


def service(k):
    # At most ceil(n/16) starts and as many ends even from a partial frame.
    n = k - 1
    return 270 + 40 * (88 + 20 + 3 + 8 * n + 40 * ((n + 15) // 16) + 1) + 30


def expected(token):
    if token == "learn":
        return 64  # initial local ARP, before learning
    if token == "nd":
        return 90
    if token.startswith("echo"):
        return max(64, (46 if token[4] == "4" else 66) + int(token[6:]))
    return {"ntp4": 94, "ntp6": 114}[token]


def audit(case, lines):
    name, plan, phase = case
    e = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        e[tag].append(tuple(map(int, values)))
    require(
        e["CONTINUOUS"] == e["RESUME"] == [(phase + 240,)] and not e["TIMER"],
        name,
        "clocks",
    )
    require(len(e["WIRE"]) == len(plan) == len(e["BUFFER"]), name, "pins")
    for i, ((raw, number, bad), (packed, err)) in enumerate(
        zip(e["WIRE"], e["BUFFER"], strict=True), 1
    ):
        require(
            not bad and not err and number == i and packed == raw + 120, name, i, "tail"
        )
    lengths = [n for _, n, _ in e["FRAME"]]
    require(
        Counter(lengths) == Counter(map(expected, plan))
        and not any(b for _, _, b in e["FRAME"]),
        name,
        "frames",
    )
    require(
        len(lengths) == len(e["COMMIT"]) == len(e["START"]) == len(e["MAC"]),
        name,
        "drain",
    )
    busy = []
    for n, (s,), (last, length), (net, words) in zip(
        lengths, e["START"], e["MAC"], e["LENGTH"], strict=True
    ):
        require(
            n == length and words == (n + 3) // 4 and last - s == (16 + 2 * n) * 40,
            name,
            n,
            "wire",
        )
        require(not busy or s >= busy[-1][1], name, "IFG")
        busy.append((s, last + 24 * 40))
    opens = {k: (debt, grant) for k, debt, grant in e["OPEN"]}
    holds = []
    for (start, *_), (take,) in zip(e["W"], e["TAKE"], strict=True):
        attempts = [k for k in opens if start <= k <= take]
        first = attempts[0]
        require(
            first >= start and attempts == list(range(first, take + 1, PERIOD)),
            name,
            "open",
        )
        holds.append((start, first, take))
    require(
        len(holds) == sum(t.startswith("ntp") for t in plan) and not e["END"][0][-1],
        name,
        "loss",
    )
    pending = 0
    ends = []
    for tick, before, mask, done, take, reserved in e["FLOW"]:
        require(
            before == pending
            and not (mask & 2)
            and (not reserved or not mask)
            and (not take or not (before or mask)),
            name,
            tick,
            "grant",
        )
        pending += mask.bit_count() + take - done
        require(0 <= pending <= 27, name, "pending")
        if done:
            ends.append(tick)
    require(not pending and ends == [n for n, _ in e["LENGTH"]], name, "finishes")
    echoes = []
    # Preserve order within a family only. IPv4 can pass a queued NDP reply.
    controls = [
        (t, k) for t, a, b in e["CTRL"] for k, enabled in [(4, a), (6, b)] if enabled
    ]
    require(
        len(controls) == plan.count("nd") + sum(t.startswith("echo") for t in plan),
        name,
        "controls",
    )
    for fam in ("4", "6"):
        tokens = [(i, s) for i, s in enumerate(plan) if s.startswith("echo" + fam)]
        grants = [t for t, k in controls if k == int(fam)][
            plan.count("nd") if fam == "6" else 0 :
        ]
        for (i, s), (start,), (stop, missing, held), grant in zip(
            tokens, e["BEGIN" + fam], e["END" + fam], grants, strict=True
        ):
            raw = e["WIRE"][i][0]
            buffered = e["BUFFER"][i][0]
            num = (int(s[6:]) + 11) // 4
            require(stop - start == 20 * (num - 1 + missing + held), name, i, "flow")
            require(
                grant >= start and buffered - grant <= 121600, name, i, "physical tail"
            )
            waiting = next(
                (
                    (first, take)
                    for _, first, take in holds
                    if first in opens and edge(first) <= grant < edge(take)
                ),
                None,
            )
            if waiting:
                require(edge(waiting[0]) == grant, name, "reserved")
            echoes.append(
                [
                    name,
                    i + 1,
                    fam,
                    expected(s),
                    start,
                    grant,
                    raw - grant,
                    buffered - grant,
                    stop - grant,
                    missing,
                    held,
                    int(waiting is not None),
                    (waiting[1] - waiting[0]) if waiting else "",
                ]
            )
    credits = [t for t, _ in e["BACK"]]
    require(
        len(credits) == len(e["WORD"]) == sum((n + 3) // 4 for n in lengths),
        name,
        "word count",
    )
    for i, ((t, data), (r, addr)) in enumerate(
        zip(e["WORD"], e["BACK"], strict=True), 1
    ):
        require(r == 5 + ((t - 5) // 10 + 3) * 10 and addr == i % 2048, name, i, "read")
    # A full store guarantees this many credits independently of the open tail.
    worst = 0
    for t, suffix, depth in e["FULL"]:
        require(suffix <= 379 and depth <= 64, name, "store")
        pos = bisect_left(credits, t)
        worst = max(worst, credits[pos + 644] - t)
    require(worst <= service(645), name, "deadline")
    # Adjacent full-length observation intervals, independent of NTP request ages.
    train = longest = windows = 0
    first = busy[0][0]
    while first + PERIOD * 20 <= busy[-1][1]:
        last = first + PERIOD * 20
        used = sum(max(0, min(last, b) - max(first, a)) for a, b in busy) // 40
        train = train + 1 if used == 8192 else 0
        longest = max(longest, train)
        windows += 1
        first = last
    return [
        name,
        phase,
        len(lengths),
        len(holds),
        len(e["FULL"]),
        e["PEAK"][-1][-1],
        worst,
        windows,
        longest,
        sum(take > first for _, first, take in holds),
        sum(take - first >= PERIOD for _, first, take in holds),
        max(take - first for _, first, take in holds),
        max(take - start for start, _, take in holds),
    ], echoes


def main(compact, sfd, out):
    out.mkdir()
    rows = []
    echoes = []
    for case in jobs():
        name = case[0]
        lines = read(compact / "suite", name)
        require(lines == read(sfd / "suite", name), name, "profiles")
        row, records = audit(case, lines)
        rows.append(row)
        echoes += records
    for file, header, items in [
        (
            "cases",
            "name phase_ns frames requests full_transitions peak_words max645_ns windows consecutive_busy delayed reopened max_open_net max_want_net",
            rows,
        ),
        (
            "echo",
            "name rx_id family bytes begin_ns grant_ns wire_after_grant_ns fifo_after_grant_ns end_after_grant_ns missing_net held_net during_wait wait_net",
            echoes,
        ),
    ]:
        with (out / (file + ".csv")).open("w", newline="") as stream:
            csv.writer(stream, lineterminator="\n").writerows([header.split(), *items])
    print("identical profiles, cases", len(rows))
    print(
        "frames requests full transitions windows delayed reopened",
        *(sum(r[i] for r in rows) for i in [2, 3, 4, 7, 9, 10]),
    )
    print(
        "maxima 645_ns consecutive_busy open_net want_net",
        *(max(r[i] for r in rows) for i in [6, 8, 11, 12]),
    )
    print("maxima service 645,1024 ns", service(645), service(1024))
    for label, group in [
        ("all", echoes),
        ("receiving", [r for r in echoes if r[6] > 0]),
        ("receiving+wait", [r for r in echoes if r[6] > 0 and r[11]]),
    ]:
        print(
            label,
            len(group),
            "max wire fifo end missing held",
            *(max(r[i] for r in group) for i in [6, 7, 8, 9, 10]),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
