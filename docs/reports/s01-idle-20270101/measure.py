#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Match every stalled NET edge and classify the cycles of each NTP wait."""

import csv
import sys
from bisect import bisect_right
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-mixed-20270101"))
sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
from analyse import audit, edge
from check import inspect, read, require
from streams import cases


def intervals(events):
    for (a, start), (b, stop) in zip(events[::2], events[1::2], strict=True):
        require(start == 1 and stop == 0 and a < b, a, b)
        yield a, b


def measure(case, lines):
    name, plan, delay, _due, phase, periods = case
    if name.startswith(("poll", "natural")):
        inspect(lines, case)
    else:
        audit((name, plan, phase), lines)
    ev = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        ev[tag].append(tuple(map(int, values)))
    require(not periods and not delay and ev["CONTINUOUS"] == [(phase + 240,)], name)
    # The reset IFG is over long before the first classified interval.
    runs = {}
    for (start,), (last, length) in zip(ev["START"], ev["MAC"], strict=True):
        require(
            last - start == (16 + 2 * length) * 40 and (start - phase - 20) % 40 == 0,
            name,
        )
        stop = last + 960
        if runs and runs[next(reversed(runs))] == start:
            runs[next(reversed(runs))] = stop
        else:
            runs[start] = stop
    starts = list(runs)

    def end(t):
        k = bisect_right(starts, t) - 1
        return runs[starts[k]] if k >= 0 else -1

    def tick(t):
        return t + (phase + 20 - t) % 40

    blocked = [t for a, b in intervals(ev["BLOCK"]) for t in range(a, b, 10)]
    stalls = 0
    age = 0
    for a, b in intervals(ev["STALL"]):
        # Every sampled TX edge in the union of the predicted intervals must
        # belong to one continuous run, including all intervening IFGs.
        require(
            end(tick(a + 6400)) > b - 20 + 164000,
            name,
            "busy window",
            a,
            b,
            end(tick(a + 6400)),
        )
        for t in range(a, b, 20):
            k = bisect_right(blocked, t - 1) - 1
            require(k >= 0 and t - blocked[k] <= 200, name, "pressure", t)
            age = max(age, t - blocked[k])
            stalls += 1
    causes = {}
    for t, pending, pressure, valid, inp, committed, nohead, noword, header in ev[
        "CAUSE"
    ]:
        require(t not in causes, name, "duplicate")
        if pressure:
            cause = "blocked"
        elif valid:
            cause = "word"
        elif inp:
            cause = "terminal"
        elif header:
            cause = "prefix"
        elif nohead:
            cause = "no_header"
        elif noword:
            cause = "no_payload"
        else:
            raise ValueError((name, t))
        causes[t] = cause
    data = Counter()
    waits = []
    opens = {k for k, *_ in ev["OPEN"]}
    for (first, *_), (take,) in zip(ev["W"], ev["TAKE"], strict=True):
        attempts = [k for k in opens if first <= k <= take]
        require(len(attempts) == 1 and take - attempts[0] < 16384, name, "window")
        data["reserved_net"] += attempts[0] - first
        data["max_open"] = max(data["max_open"], take - attempts[0])
        wait = take - first
        waits.append(wait)
        idle = 0
        for t in range(edge(first), edge(take), 20):
            cause = causes.pop(t)
            data[cause] += 1
            tx = tick(t)
            if tx < t + 20 and tx >= end(tx):
                data["idle_" + cause] += 1
                idle += 1
        if idle:
            # One IPv4 upstream poll is the only commitment ahead of NTP.
            polls = [
                k
                for k, debt, grant, done, taken, reserve in ev["FLOW"]
                if grant == 1 and not debt and k <= first
            ]
            require(polls and take - polls[-1] == 49 and idle * 2 == wait, name, "poll")
            require(
                any(
                    k == take - 1 and debt == 1 and done and not grant
                    for k, debt, grant, done, *_ in ev["FLOW"]
                ),
                name,
                "finish",
            )
            require(
                all(
                    not committed and debt == 1
                    for t, debt, _, _, _, committed, *_ in ev["CAUSE"]
                    if edge(first) <= t < edge(take)
                ),
                name,
                "empty",
            )
        data["idle_waits"] += int(idle > 0)
        data["idle_tx"] += idle
    require(not causes, name, "unused")
    row = {
        "case": name,
        "eligible": len(waits),
        "delayed": sum(w > 0 for w in waits),
        "max_wait": max(waits),
        "wait_net": sum(waits),
        "reserved_net": data["reserved_net"],
        "max_open": data["max_open"],
        "stall_net": stalls,
        "max_age_ns": age,
    }
    for k in [
        "idle_waits",
        "idle_tx",
        "blocked",
        "word",
        "terminal",
        "prefix",
        "no_header",
        "no_payload",
    ]:
        row[k] = data[k]
        if k not in ("idle_waits", "idle_tx"):
            row["idle_" + k] = data["idle_" + k]
    return row


def main(compact, sfd, table):
    rows = []
    for case in cases():
        name = case[0]
        lines = read(compact / "suite", name)
        require(lines == read(sfd / "suite", name), name, "profiles")
        rows.append(measure(case, lines))
    with table.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    for group in ["line", "queue", "natural", "poll", ""]:
        subset = [r for r in rows if r["case"].startswith(group)]
        print(
            group or "total",
            len(subset),
            "cases per profile",
            *(
                f"{k}={fn(r[k] for r in subset)}"
                for k in rows[0]
                if k != "case"
                for fn in [max if k.startswith("max") else sum]
            ),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
