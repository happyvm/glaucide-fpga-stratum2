#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Follow controls from first valid to the final MII nibble in FIFO order."""

import csv
import runpy
import sys
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, deque
from pathlib import Path

from budget import BRIDGE, MASK, WIRE, budgets

HERE = Path(__file__).resolve().parent
prev = HERE.parent / "s01-turn-20270101"
sys.path.insert(0, str(prev))
prior = runpy.run_path(str(prev / "measure.py"))
limit = {key: ns for key, h, ns in budgets()}
max_h = {key: h for key, h, ns in budgets()}
cols = [
    "offer_grant",
    "open_grant",
    "open_eth",
    "grant_eth",
    "eth_net",
    "net_commit",
    "commit_sfd",
    "commit_fcs",
    "grant_fcs",
    "offer_net",
    "offer_commit",
    "offer_fcs",
]


def analyze(lines, job):
    name = job[0]
    _, _, total = prior["parse"](lines, job)
    starts = {}
    opens = {}
    grants = {}
    events = defaultdict(list)
    for line in lines:
        tag, *data = line.split()
        if tag == "WIRE":
            events[tag].append((int(data[0]), bytes.fromhex(data[1])[8:]))
        elif tag in ("PORT", "PATH", "COMMIT", "GAPS", "LENGTH"):
            events[tag].append(list(map(int, data)))
    done = []
    for t, off, g, free, reserve, take, finished, earned, pending in events["PORT"]:
        if finished:
            done.append(t)
        for bit in (4, 8, 16):
            if off & bit:
                starts.setdefault(bit, t)
                if not reserve:
                    opens.setdefault(bit, t)
            if g & bit:
                first = starts.pop(bit)
                opened = opens.pop(bit)
                assert first <= opened <= t and opened - first <= MASK
                grants[t, bit] = (first, opened, t)
    assert not starts and not opens
    ip = {2: deque(), 4: deque()}
    headers = []
    for t, sel, issued, ctrl in events["PATH"]:
        assert not ctrl & ~issued
        if sel:
            record = grants.pop((t, 16)) if sel == 1 else ip[sel].popleft()
            headers.append((sel, t, record))
        for lane, queue in ip.items():
            if (issued * 2) & lane:
                queue.append(grants.pop((t, lane * 2)) if (ctrl * 2) & lane else None)
                assert len(queue) <= 4
    assert not any(ip.values()) and not grants and total == len(headers)
    times = [t for lane, t, record in headers]
    assert times == sorted(set(times))
    rows = []
    for num, (
        (lane, eth, control),
        net,
        (commit,),
        (sfd, frame),
        (cycle, words),
    ) in enumerate(
        zip(
            headers,
            done,
            events["COMMIT"],
            events["WIRE"],
            events["LENGTH"],
            strict=True,
        )
    ):
        end = sfd + 80 * len(frame)
        assert eth < net < commit < sfd < end and net == 495 + 20 * cycle
        assert (
            words == (len(frame) + 3) // 4
            and net + BRIDGE >= commit
            and end - commit <= WIRE
        )
        actual = {0x806: 1, 0x800: 2, 0x86DD: 4}[int.from_bytes(frame[12:14], "big")]
        assert actual == lane
        if lane == 1:
            kind = "startup" if num == 0 else "arp"
        elif frame[23 if lane == 2 else 20] == 17:
            assert control is None
            continue
        else:
            kind = "icmp4" if lane == 2 else ("nd" if frame[54] == 136 else "icmp6")
        offer, opened, grant = control
        family = "arp" if lane == 1 else "icmp"
        assert offer <= opened <= grant <= eth
        start = bisect_left(times, opened)
        last = bisect_right(times, net)
        assert bisect_right(times, grant) - start <= max_h[family + "_open_grant"]
        assert num + 1 - start <= max_h[family + "_open_eth"]
        assert last - start <= max_h[family + "_open_net"]
        assert last - bisect_right(times, grant) <= max_h[family + "_grant_fcs"]
        assert last - num - 1 <= 5
        delays = [
            grant - offer,
            grant - opened,
            eth - opened,
            eth - grant,
            net - eth,
            commit - net,
            sfd - commit,
            end - commit,
            end - grant,
            net - offer,
            commit - offer,
            end - offer,
        ]
        for key, val in zip(cols, delays, strict=True):
            if family + "_" + key in limit:
                assert val <= limit[family + "_" + key]
        rows.append([name, num, kind, len(frame), *delays])
    (gaps,) = events["GAPS"]
    for gap, key in zip(gaps, ("ip", "ip", "eth"), strict=True):
        assert gap * 20 <= limit[key + "_no_slot"]
    return rows, [name, total, len(rows), *(gap * 20 for gap in gaps)]


def write(path, title, rows):
    with path.open("w") as out:
        writer = csv.writer(out, lineterminator="\n")
        writer.writerow(title)
        writer.writerows(rows)


def main(path, out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    rows = []
    suite = []
    for base, jobs in ((path, prior["jobs"]), (path / "locked", prior["locked_jobs"])):
        for job in jobs():
            lines = prior["read"](base / "compact", job[0])
            assert lines == prior["read"](base / "sfd", job[0]), job[0]
            result, case = analyze(lines, job)
            rows.extend(result)
            suite.append(case)
    print(
        "cases frames controls per profile",
        len(suite),
        sum(c[1] for c in suite),
        len(rows),
    )
    print(
        "max no-slot ns IPv4 IPv6 Ethernet",
        *(max(v[i] for v in suite) for i in (3, 4, 5)),
    )
    title = [key + "_ns" for key in cols]
    write(
        out / "cases.csv",
        ["case", "frames", "controls", "ip4_gap_ns", "ip6_gap_ns", "eth_gap_ns"],
        suite,
    )
    write(
        out / "paths.csv",
        ["case", "frame_index", "class", "bytes", *title],
        [x for x in rows if x[2] not in ("nd", "startup")],
    )
    summary = []
    for key, count in sorted(Counter(v[2] for v in rows).items()):
        sample = [r[4:] for r in rows if r[2] == key]
        summary.append([key, count, *map(max, zip(*sample, strict=True))])
    write(out / "maxima.csv", ["class", "count", *title], summary)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
