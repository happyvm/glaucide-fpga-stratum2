#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Audit both event streams and reconstruct every denied NET opening."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from campaign import jobs

PERIOD = 16384


def require(test, *context):
    if not test:
        raise ValueError(context)


def read(root, name):
    return [
        s
        for s in (root / name / "events").read_text().splitlines()
        if not s.startswith("- ")
    ]


def inspect(lines, case):
    name, plan, delay, due, phase, periods = case
    ev = defaultdict(list)
    for line in lines:
        tag, *values = line.split()
        ev[tag].append(tuple(map(int, values)))
    ((until, full, starts, takes, end, waiting),) = ev["END"]
    ((rep, arp, _bursts),) = ev["SOURCE"]
    ((count, combined, inputs),) = ev["TOTAL"]
    expected = sum(isinstance(t, str) and t.startswith("ntp") for t in plan)
    require(
        expected == starts == takes == len(ev["W"]) == len(ev["TAKE"])
        and not end
        and not waiting,
        "drain",
        name,
    )
    require(
        ev["RESUME"] == [(phase + 240 + delay,)]
        and ev["CONTINUOUS"] == [(phase + 240 + delay + periods * 327680,)],
        "clock",
        name,
    )
    require(len(ev["TIMER"]) == (due >= 0), "timer", name)
    require(
        inputs
        == sum(not isinstance(t, int) and t not in ("gap", "silent") for t in plan),
        "RX",
        name,
    )
    require(rep == plan.count("arp"), "ARP generation", name)
    require(len(ev["OPEN"]) == len(ev["STATE"]), "state", name)
    debt = 0
    finish = []
    poll = []
    grant_arps = 0
    service = []
    collisions = []
    previous = -1
    for tick, before, mask, done, take, reserved in ev["FLOW"]:
        require(
            previous < tick < until
            and before == debt
            and not (mask & 2)
            and (not reserved or not mask),
            "input",
            name,
            tick,
        )
        require(not take or not (before or mask), "priority", name, tick)
        require(not done or before, "underflow", name, tick)
        debt += mask.bit_count() + take - done
        require(0 <= debt <= 27, "bound", name, tick)
        if done:
            finish.append(tick)
        if take:
            service.append((tick,))
        if mask & 1:
            poll.append(tick)
        if mask & 16:
            grant_arps += 1
        if mask == 16 and done and before == 1:
            collisions.append(tick)
        previous = tick
    require(not debt and service == ev["TAKE"] and grant_arps == arp, "balance", name)
    require(
        finish == [tick for tick, _ in ev["LENGTH"]]
        and sum(w for _, w in ev["LENGTH"]) == count,
        "FCS",
        name,
    )
    require(len(ev["COMMIT"]) == len(finish), "commit", name)
    opens = {tick: (before, mask) for tick, before, mask in ev["OPEN"]}
    edges = {
        tick: (valid, ready, drain, hold)
        for tick, valid, ready, drain, hold, _ in ev["EDGE"]
    }
    delays = []
    for (begin, initial, masked, _, _), (taken,) in zip(
        ev["W"], ev["TAKE"], strict=True
    ):
        require(not masked and taken >= begin, "initial", name)
        attempts = [k for k in opens if begin <= k <= taken]
        require(
            attempts == list(range(begin, taken + 1, PERIOD))
            and opens[begin][0] == initial,
            "spacing",
            name,
            begin,
        )
        for k in attempts:
            if k != taken:
                require(opens[k] != (0, 0), "unjustified refusal", name, k)
                if opens[k][1] & 16:
                    require(edges[k] == (1, 1, 0, 0), "ARP handshake", name, k)
        delays.append(taken - begin)
    first = ev["W"][0][0]
    retries = [t for t in opens if first < t < ev["TAKE"][0][0]]
    if name in ("cold_repeat", "same", "cold_last", "last"):
        require(len(retries) == periods + 1, "rounds", name)
        offset = int(name in ("cold_last", "last"))
        state = {
            tick: (words, seg, used, depth)
            for tick, words, seg, used, depth in ev["STATE"]
        }
        for j, tick in enumerate(retries):
            require(
                opens[tick] == (1 - offset, 16) and tick - offset in finish,
                "ARP repeat",
                name,
                tick,
            )
            require(
                state[tick] == (1056 + 16 * j, 0, 1024, 64), "full store", name, tick
            )
        if not offset:
            require(retries == collisions, "coincidences", name)
    if name.startswith(("mix", "edge_")):
        require(opens[first + PERIOD] == (1, 29), "four sources", name)
    if name == "repeat":
        require(poll == [1565812] and opens[poll[0]] == (1, 17), "scheduled poll")
        require(
            opens[poll[0] + PERIOD] == (2, 0) and opens[poll[0] + 2 * PERIOD] == (1, 0),
            "release",
        )
    if not delay:
        require(not retries and max(delays) < PERIOD, "continuous", name)
    return (
        name,
        phase,
        delay,
        periods,
        due,
        inputs,
        arp,
        len(poll),
        combined,
        full,
        starts,
        len(finish),
        len(collisions),
        len(retries),
        delays[0],
        max(delays),
        20 * max(delays),
    )


def main(sfd, compact, out):
    out.mkdir()
    with (out / "cases.csv").open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(
            [
                "case",
                "phase_ns",
                "pause_ns",
                "interruptions",
                "timer_net",
                "rx",
                "arp_grants",
                "poll_grants",
                "sources",
                "full_net",
                "ntp",
                "finishes",
                "same_edge",
                "first_reopens",
                "first_wait_net",
                "max_wait_net",
                "max_wait_ns",
            ]
        )
        for case in jobs():
            name = case[0]
            lines = read(sfd, name)
            require(lines == read(compact, name), "profile divergence", name)
            row = inspect(lines, case)
            writer.writerow(row)
            if name in ("cold_repeat", "repeat", "edge_last", "natural1"):
                selected = [
                    s
                    for s in lines
                    if s.split()[0]
                    in (
                        "W",
                        "OPEN",
                        "TAKE",
                        "LAST",
                        "STATE",
                        "FLOW",
                        "CONTINUOUS",
                        "RESUME",
                        "END",
                        "SOURCE",
                        "TOTAL",
                    )
                ]
                (out / (name + ".txt")).write_text("\n".join(selected) + "\n")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
