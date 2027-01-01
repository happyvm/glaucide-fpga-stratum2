#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count effective openings and check repeating arbitration trajectories."""

import csv
import itertools
import sys
from collections import Counter
from pathlib import Path

from cases import jobs, profiles, targets


def trace(root, name):
    return [
        line
        for line in (root / "suite" / name / "events").read_bytes().splitlines()
        if not line.startswith(b"- ")
    ]


def measure(name, lines):
    kind, other, nd, count = name.split("-")
    nd, count = int(nd), int(count)
    bit = targets[other]
    natural = count == 151
    before = 27 if count == 119 else 50
    expected = Counter(
        [64]
        + [94] * natural
        + [90] * nd
        + [profiles[kind]] * (before + count)
        + [{"arp": 64, "short4": 64, "short6": 66, "poll": 94}[other]]
    )
    ports = []
    loop = {}
    lengths = Counter()
    for line in lines:
        if line.startswith(b"PORT "):
            ports.append(list(map(int, line.split()[1:])))
        elif line.startswith(b"LOOP "):
            _, time, vector = line.split(b" ", 2)
            loop[int(time)] = vector
        elif line.startswith(b"MAC "):
            lengths[int(line.split()[2])] += 1
    assert lengths == expected, (name, lengths, expected)
    end, _, full, wants, takes, pending, waiting = lines[-1].split()
    assert (
        end == b"END"
        and int(wants) == int(takes) == count + before
        and int(pending) == int(waiting) == 0
    )
    assert bool(int(full)) == bool(nd)
    # Last grant for this source excludes initial ARP and the ND warm-up.
    grants = [i for i, p in enumerate(ports) if p[2] & bit]
    assert len(grants) == 1 + {"arp": 1, "short6": nd}.get(other, 0)
    stop = grants[-1]
    first = stop
    while first and ports[first - 1][1] & bit and not ports[first - 1][2] & bit:
        first -= 1
    offer = ports[first][0]
    grant = ports[stop][0]
    assert offer > 300000
    # Check every poll, including the two unforced timer expiries.
    polls = [i for i, p in enumerate(ports) if p[1] & 1]
    poll_wait = 0
    assert bool(polls) == (natural or other == "poll")
    if polls:
        last = polls[-1]
        assert ports[last][2] & 1 and not ports[last][5]
        assert all(ports[i][5] and not ports[i][2] & 1 for i in polls[:-1])
        assert sum(ports[i][6] for i in polls) <= 1
        poll_wait = (ports[last][0] - ports[polls[0]][0]) // 20
        if natural:
            assert not any(line.startswith(b"TIMER ") for line in lines)
            assert offer < ports[polls[0]][0] <= ports[last][0] < grant
            assert ports[last][1] & bit and ports[last][-1] & bit
    missed = free = 0
    edges = []
    for i in range(first, stop):
        t, requests, _, idle, _, mask, take, *_ = ports[i]
        assert requests & bit
        if not mask:
            duration = (ports[i + 1][0] - t) // 20
            missed += duration
            free += duration * bool(idle & bit)
        if take:
            edges.append(t)
    period = longest = run = 0
    previous = None
    for start, finish in itertools.pairwise(edges):
        # A closed transition sequence has identical state at both ends.
        if loop[start] != loop[finish]:
            previous = None
            run = 0
            continue
        vector = tuple(loop[t] for t in range(start, finish, 20))
        if previous == vector:
            run += 1
        else:
            run = 1
        previous = vector
        if run > longest:
            longest = run
            period = len(vector)
            segment = [p for p in ports[first:stop] if start <= p[0] < finish]
            openings = [p for p in segment if not p[5]]
            assert len(openings) == 1
            opened = openings[0]
            assert opened[0] - start == 353 * 20 and not opened[3] & bit
            assert opened[-1] & bit and opened[8] == 1 and opened[9] == opened[10] == 0
            assert segment[segment.index(opened) + 1][10] == 16383
            assert segment[segment.index(opened) + 1][0] == opened[0] + 20
            assert segment[-1][7] and segment[-1][0] == finish - 20
            assert segment[0][5] and segment[0][6] and not segment[0][8]
    assert free == 0
    if count == 119:
        assert missed == 1 and len(edges) == 1
    if nd and (
        (kind == "signed6" and other == "short6") or (other == "arp" and kind != "ntp4")
    ):
        assert longest >= (50 if natural else count)
        assert period == 4 * (profiles[kind] + 20)
    return {
        "case": name,
        "poll_wait_net": poll_wait,
        "offer_ns": offer,
        "grant_ns": grant,
        "wait_net": (grant - offer) // 20,
        "missed_net": missed,
        "free_missed": free,
        "takes_waiting": len(edges),
        "period_net": period,
        "identical_periods": longest,
        "full_net": int(full),
        "replies": int(takes),
        "mac": sum(lengths.values()),
    }


def main(compact, sfd, table):
    rows = []
    for name, *_ in jobs():
        a = trace(compact, name)
        assert a == trace(sfd, name), name
        rows.append(measure(name, a))
    with table.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(
        "identical pairs",
        len(rows),
        "replies/profile",
        sum(row["replies"] for row in rows),
        "MAC/profile",
        sum(row["mac"] for row in rows),
    )
    for other in targets:
        part = [row for row in rows if row["case"].split("-")[1] == other]
        print(
            other,
            "maximum wait (NET)",
            max(row["wait_net"] for row in part),
            "max identical periods",
            max(row["identical_periods"] for row in part),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
