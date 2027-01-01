#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate SFD, stamps and admission events without using scheduler outputs as an oracle."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

from run import jobs, target


def analyze(compact, sfd_root, job):
    name, _phase, pair, code, loss = job

    def read(base):
        return "\n".join(
            x
            for x in (base / "cases" / name / "events").read_text().splitlines()
            if not x.startswith("- ")
        )

    text = read(compact)
    assert text == read(sfd_root), name
    events = defaultdict(list)
    for line in text.splitlines():
        key, *data = line.split()
        events[key].append(data)

    def numbers(tag):
        return [list(map(int, q)) for q in events[tag]]

    polls = target(text)
    stamps = {}
    for (wire, _), (capture, stamp), (_, returned) in zip(
        events["WIRE"], events["CAP"], events["RET"], strict=True
    ):
        assert stamp == returned and 20 <= int(capture) - int(wire) <= 30
        stamps[int(wire)] = int(stamp, 16)
    n0 = 2 if pair else 1
    count = n0 + 2 * (code == "RATE")
    assert len(polls) == count and len(stamps) == 771 + count
    assert len({q[1] for q in polls}) == 1 and len({q[3] for q in polls}) == count
    assert numbers("CHECKED")[0][1:] == [count, count, count]
    assert [row[1:] for row in events["CHK"]] == [
        ["494e4954", "0", "1"],
        [code.encode().hex(), "1", "1"],
    ]
    offers = numbers("OFFER")
    ack = numbers("ACK")
    fire = numbers("POLL")
    k = numbers("KOD")
    denied = code != "RATE"
    assert k[0][1:] == [0, 0, int(denied), 2 if pair else 0, 3 if pair else 1]
    assert len(k) == 1 + (pair and denied)
    if pair:
        assert offers[1][-1] == fire[1][-1] == 1
        assert fire[1][0] < k[0][0] < polls[1][0] < ack[1][0]
        if denied:
            assert k[1][1:] == [1, 0, 1, 2, 2] and k[1][0] < polls[1][0]
    lost = [q for q in numbers("EXPIRE") if q[-1]]
    assert len(lost) == int(loss != 0)
    if loss:
        assert 524288 * 40 < lost[0][0] - fire[loss - 1][0] < 2 * 524288 * 40 + 1000
    assert len(events["RETIRED"]) == 3 * n0 * denied
    assert len(events["BEFORE"]) == len(events["AFTER"]) == 2 * (not denied)
    distance = []
    for i, ((sfd, _, port, _, poll), offer, start, notice) in enumerate(
        zip(polls, offers, fire, ack, strict=True)
    ):
        peer = port & 3
        assert peer == offer[1] == start[1]
        assert offer[0] < start[0] < sfd < notice[0]
        assert notice[0] - start[0] <= 9607220
        assert poll == (6 if i < n0 else 7)
        assert bool(notice[2]) == (i + 1 == loss)
        assert bool(notice[3]) == (i + 1 != loss and (not denied or i == 0))
        assert notice[4] == (0 if denied and i else 1 << peer)
        if i >= n0:
            previous = polls[i - 1][0]
            before, base, t0, prior = numbers("BEFORE")[i - n0]
            after, again, t1, new = numbers("AFTER")[i - n0]
            assert previous < before < offer[0] < after
            assert base == again and prior == i and new == i + 1
            assert base + 8191 == t0 and t1 == t0 + 1 and offer[2] == t1
            assert base == (
                lost[0][2]
                if i == loss
                else ack[i - 1][1]
                if pair
                else stamps[previous] >> 26
            )
            assert peer == (int(pair) if i == n0 else 0)
            gap = (stamps[sfd] >> 26) - (stamps[previous] >> 26)
            assert gap >= 8192
            distance.append(gap)
    return (
        name,
        len(stamps),
        count,
        len(k),
        len(events["RETIRED"]),
        int(pair),
        polls[1][0] - k[0][0] if pair else "",
        max(a[0] - b[0] for a, b in zip(ack, fire, strict=True)),
        lost[0][0] - fire[loss - 1][0] if loss else "",
        *(distance or ("", "")),
    )


def main(compact, sfd):
    if not __debug__:
        raise RuntimeError("enable assertions")
    out = csv.writer(sys.stdout, lineterminator="\n")
    out.writerow(
        [
            "case",
            "frames",
            "polls",
            "actions",
            "dead_checks",
            "full_before_action",
            "action_to_pending_sfd_ns",
            "max_word40_return_ns",
            "lost_wait_ns",
            "gap1_ticks",
            "gap2_ticks",
        ]
    )
    for job in jobs():
        out.writerow(analyze(compact, sfd, job))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
