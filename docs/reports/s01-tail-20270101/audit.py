#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate RX, per-source transfers, FCS and credit returns on the two tops."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from replay import HERE, cases

sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
from check import inspect, read, require

NET, TX = 20, 40
TICK = 42100
T = 495 + NET * TICK
PERIOD = 16384
SLOTS = 2 + 16 + 2
SIZES = [16, 16, 380, 325, 24]
TAIL = sum(SIZES) - 4
K = TAIL + SLOTS + 1


def service(k):
    # Cost of the first k-1 transfers. A start costs 16 after the initial
    # fetch. Confirmation fits inside the remaining work after every end.
    previous = k - 1
    ticks = (
        23 + 2 + 8 * previous + 16 * ((previous + 15) // 16) + 24 * (previous // 16) + 1
    )
    return 270 + TX * ticks + 30


def analyse(case, lines, selected):
    name, plan, delay, due, phase, _ = case
    inspect(lines, case)
    ev = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        ev[tag].append(tuple(map(int, values)))
    require(
        plan[68:70] == ["error6", "long4"] and delay == 842240 and due == 30000,
        name,
        "inputs",
    )
    resume = ev["CONTINUOUS"][0][0]
    require(resume == T + phase - 15 and (resume <= T) == selected, name, "phase")
    require(ev["INITIAL"] == [(T, 1521, 2042, 0, 1024, 0, 1, 1232)], name, "prefix")
    require(
        (TICK, 1, 29, 0, 0, 0) in ev["FLOW"]
        and (TICK, 1044, 4, 1024, 64) in ev["STATE"],
        name,
        "opening",
    )
    require(
        [n for _, n in ev["LENGTH"][:65]] == [16] * 65
        and [m for at, m in ev["L2"] if at < T] == [1] * 66,
        name,
        "ARP prefix",
    )
    take = ev["TAKE"][0][0]
    until = 495 + NET * take
    ends = [(tick, size) for tick, size in ev["LENGTH"] if TICK <= tick < take]
    require(
        [s for _, s in ends] == SIZES
        and ends[-1][0] + 1 == take
        and take < TICK + PERIOD,
        name,
        "last opportunity",
    )
    require(
        [m for at, m in ev["L2"] if T <= at < until] == [1, 2, 4, 2],
        name,
        "Ethernet order",
    )

    def rx(tag, n):
        return ev[tag][n - 1]

    require(
        all(
            rx(tag, n)[1] == n and rx(tag, n)[-1] == 0
            for n in (69, 70)
            for tag in ("LASTRX", "PUSH", "RXFCS")
        ),
        name,
        "RX integrity",
    )
    raw = rx("LASTRX", 70)[0]
    push = rx("PUSH", 70)[0]
    pop = rx("POP", 70)[0]
    verified = rx("RXFCS", 70)[0]
    require(
        rx("PUSH", 70)[2] == 1855 and raw < push < T < pop < verified, name, "RX tail"
    )
    require(
        ev["VERIFIED"] == [(644375, 1240)] and rx("RXFCS", 69)[0] < 644375 < T,
        name,
        "quoted packet",
    )
    src6 = ev["SRC6"]
    require(
        [(index, last) for _, index, last in src6]
        == [(i, int(i == 309)) for i in range(310)]
        and src6[1][0] < T <= src6[2][0],
        name,
        "local error",
    )
    require(ev["ECHO"][0] == (649535, 1480), name, "IPv4 echo")
    last4 = next(t for t, _, _, send, last in ev["SRC4"] if send and last)
    rx4 = ev["RX4"][0][0]
    ip4 = ev["IP4"][0][0]
    body = [(t, v, r, s) for t, v, r, s, _ in ev["SRC4"] if T <= t <= last4]
    require(
        [t for t, *_ in body] == list(range(T, last4 + 1, NET))
        and all(v and s == r for _, v, r, s in body),
        name,
        "RX bubble",
    )
    require(
        sum(s for _, _, _, s in body) == 368
        and sum(s for t, _, _, s, _ in ev["SRC4"] if t < T) == 2,
        name,
        "echo transfers",
    )
    require(last4 - T <= (165180 if selected else 165200), name, "echo deadline")
    require(verified < rx4 < last4 < ip4 < 495 + NET * ends[2][0], name, "stages")
    require(src6[-1][0] < ev["IP6"][0][0] < 495 + NET * ends[3][0], name, "ICMP6 end")
    credits = [t for t, _ in ev["RETURN"]]
    require(len(credits) == len(ev["READ"]) and len(credits) >= 1024, name, "returns")
    for i, ((r, pos), (s, end)) in enumerate(
        zip(ev["READ"], ev["RETURN"], strict=True)
    ):
        require(
            pos == i % 2048
            and end == (i + 1) % 2048
            and s == 5 + ((r - 5) // 10 + 3) * 10,
            name,
            "address",
        )
    require(0 < ev["READ"][0][0] - max(T, resume) <= 270 + TX, name, "first read")
    require(
        credits[0] >= T
        and credits[K - 1] - max(T, resume) <= service(K) < PERIOD * NET,
        name,
        "service",
    )
    sent = [s for (s,) in ev["SENT"] if T <= s < until]
    require(
        len(ev["SENT"]) == len(credits)
        and len(credits) == sum(size for _, size in ev["LENGTH"]),
        name,
        "word balance",
    )
    ready = [s for s, b in ev["EF"] if T <= s < until and not b]
    require(
        len(sent) == len(ready) == TAIL and sent[-1] + NET == until, name, "FCS work"
    )
    require(
        all(0 <= s - r <= NET for s, r in zip(sent, ready, strict=True)),
        name,
        "FCS source",
    )
    # Verify a free slot is really used before the queue becomes full again.
    require(
        [at for at, b in ev["EF"] if T <= at < until and b]
        == [s + NET for s in sent[:-1]],
        name,
        "EF refill",
    )
    delay_ns = [s - r for s, r in zip(sent, credits[:TAIL], strict=True)]
    require(
        [i + 1 for i, d in enumerate(delay_ns) if d > 120] == [16, 32, 48]
        and min(delay_ns) >= 0
        and max(delay_ns) <= 740,
        name,
        "wait",
    )
    cookie = [t for (t,) in ev["COOKIE"] if T <= t < until]
    require(
        cookie == [credits[n - 1] + 10 * j for n in [16, 32, 48] for j in range(1, 65)],
        name,
        "cookie waits",
    )
    count = sum(t < T + PERIOD * NET for t in credits)
    require(
        count >= K
        and credits[K - 1] - T < PERIOD * NET
        and credits[TAIL - 1] - max(T, resume) <= service(TAIL),
        name,
        "window",
    )
    return [
        name,
        int(selected),
        resume - T,
        raw - T,
        push - T,
        pop - T,
        verified - T,
        rx4 - T,
        last4 - T,
        ip4 - T,
        src6[-1][0] - T,
        len(body) - 368,
        *[tick - TICK for tick, _ in ends],
        take - TICK,
        TICK + PERIOD - 1 - take,
        credits[TAIL - 1] - T,
        credits[K - 1] - T,
        count,
        max(delay_ns),
    ]


def main(compact, sfd, out):
    with (HERE.parent / "s01-space-20270101/open.csv").open() as stream:
        chosen = {r["name"] for r in csv.DictReader(stream) if r["mask"] == "29"}
    require(len(chosen) == 15, "target")
    rows = []
    for case in cases():
        name = case[0]
        lines = read(compact / "suite", name)
        require(lines == read(sfd / "suite", name), name, "profiles")
        rows.append(analyse(case, lines, name in chosen))
    require(len(rows) == 40 and sum(r[1] for r in rows) == 15, "coverage")
    header = [
        "name",
        "target",
        "resume_ns",
        "rx_end_ns",
        "rx_push_ns",
        "rx_pop_ns",
        "rx_fcs_ns",
        "rx4_ns",
        "echo_end_ns",
        "ip4_end_ns",
        "quote_end_ns",
        "echo_blocked_net",
        "arp0_net",
        "arp1_net",
        "echo_net",
        "error_net",
        "poll_net",
        "take_net",
        "slack_net",
        "credit757_ns",
        "credit778_ns",
        "credits_window",
        "max_delay_ns",
    ]
    with out.open("w", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows([header, *rows])
    print("profiles identical, cases", len(rows), "target", len(chosen))
    print("residual, in transit, strict progress", TAIL, SLOTS, K)
    print("bounds in ns", service(TAIL), service(K))
    print("columns: target min/max and all phases min/max")
    for label, col in zip(header[2:], list(zip(*rows))[2:], strict=True):
        target = [v for v, r in zip(col, rows, strict=True) if r[1]]
        print(label, min(target), max(target), min(col), max(col))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
