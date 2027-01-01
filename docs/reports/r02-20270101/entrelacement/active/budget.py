#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound sampler ticks before T1 delivery, charging disjoint active TX intervals."""

import csv
import runpy
import sys
from pathlib import Path

REPORTS = Path(__file__).resolve().parents[3]
service = runpy.run_path(str(REPORTS / "s01-ntp-20270101/budget.py"))
prior = service["prior"]
store = runpy.run_path(str(REPORTS / "store-20261231/budget.py"))
TX, NET, SYS = 40, 20, 10  # min TX interval, NET and SYS periods (ns)


def active(ns):
    # Both endpoints included. A pause can only decrease this count.
    return ns // TX + 1


def budget():
    if not __debug__:
        raise RuntimeError("Enable assertions")
    # Sample the last strictly preceding NET edge. Spacing suffices, even
    # when an interruption changes the parity of that edge in NET.
    skip = prior["SKIP"]
    assert TX >= 2 * NET and (skip - 1) * TX - 8 * NET > prior["RX"]
    late = active(prior["RX"] + 7 * NET)
    assert late == prior["late"]
    limit = service["AT_PORT"]
    frames, h = limit + 5, limit + 5
    heads, grants, udp = h + 2, h + 6, h + 8
    ready = skip + frames * (380 + 1) + (h + 5) + 3 * h
    ready += heads + grants + heads + grants + udp
    ready += 370 * (grants + 2) + late * grants
    # Cross-check the inventory against S01. Its wall-time busy term is
    # deliberately excluded from the new accounting below.
    busy = 88 + 30 + 1044 * 8 + 86 * 40 + frames * 3076
    assert (busy + ready + 1) * TX + NET == service["UDP"]

    # A refused word implies an unread committed prefix. Charge a complete
    # block once, then resume strictly after that block (one possible tail).
    batch = 600
    assert 3 * SYS < TX
    assert 645 - 1 - active(200 + NET) >= batch
    assert store["WORDS"] == 1024 and store["FRAMES"] == 64
    assert store["TICKS"] == 12332 and store["FEEDBACK"] == 20
    feedback = 22
    assert feedback >= 18 + active(4 * SYS) + 1
    publication = 6 + active(3 * SYS)
    drain = publication + store["TICKS"] + 65 * (feedback - store["FEEDBACK"])
    block = 12500
    assert drain < block
    inflight = 2 + 16 + 2
    words = store["WORDS"] + inflight + (5 + h) * 380
    blocks = words // batch + 1
    assert (blocks - 1) * batch <= words < blocks * batch
    per_word = 250
    first = publication + store["AFTER"] + feedback + 1 + active(3 * SYS)
    last = store["AFTER"] + feedback + active(SYS)
    assert active(200) + first + last < per_word
    delivery = 30
    assert feedback + active(100) + active(90) < delivery
    charges = [
        ("poll40_to_publication", 7 + 1),
        ("skip_and_ready", ready),
        ("full_blocks", (blocks - 1) * block),
        ("possible_tail", block),
        ("net_boundary", 1),
        ("to_commit", inflight * per_word),
        ("after_commit", block),
        ("delivery", delivery),
        ("sampler_pipeline", 3),
    ]
    total = sum(n for _, n in charges)
    threshold = 1 << 19
    assert threshold * TX == service["TIMEOUT"] and total < threshold
    return charges + [
        ("total", total),
        ("threshold", threshold),
        ("margin", threshold - total),
    ]


if __name__ == "__main__":
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["charge", "ticks"])
    writer.writerows(budget())
