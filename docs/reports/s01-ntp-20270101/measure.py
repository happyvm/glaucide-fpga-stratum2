#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate the top's route, UDP, IP, Ethernet, NET, SYS and MII events."""

import csv
import runpy
import sys
from bisect import bisect_left, bisect_right
from collections import defaultdict, deque
from pathlib import Path

import budget as b

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-turn-20270101"))
prior = runpy.run_path(str(HERE.parent / "s01-turn-20270101/measure.py"))
columns = [
    "offer_grant",
    "grant_pub",
    "final_pub",
    "pub_ip",
    "ip_eth",
    "eth_net",
    "grant_net",
    "grant_commit",
    "grant_sfd",
    "grant_fcs",
    "final_fcs",
]


def analyze(lines, job):
    name = job[0]
    _, _, total = prior["parse"](lines, job)
    rec = defaultdict(list)
    for line in lines:
        tag, *data = line.split()
        if tag == "WIRE":
            rec[tag].append((int(data[0]), bytes.fromhex(data[1])[8:]))
        elif tag in (
            "PORT",
            "PATH",
            "COMMIT",
            "LENGTH",
            "STEPS",
            "META",
            "LASTRP",
            "ARM",
            "ANCHOR",
        ):
            rec[tag].append(list(map(int, data)))
    r = deque(rec["META"])
    rp = deque(rec["LASTRP"])
    arm = deque(rec["ARM"])
    anchors = deque(rec["ANCHOR"])
    presentations = deque()
    held = False
    for t, offer, accepted, *_ in rec["PORT"]:
        if offer & 1 and not held:
            presentations.append(t)
        held = bool(offer & 1 and not accepted & 1)
    requests = {1: deque(), 2: deque()}
    ready = {1: deque(), 2: deque()}
    ip = {1: deque(), 2: deque()}
    server = deque()
    for t, take, grants, uq, ut, full, used, s4, s6 in rec["STEPS"]:
        if take:
            (offer,) = r.popleft()
            last, bad = rp.popleft()
            assert not bad and 0 < t - offer <= b.SERVER + b.MASK + 20
            server.append([offer, t, last, 0, full])
        if grants & 1:
            first = presentations.popleft()
            at, mask = arm.popleft()
            assert 0 <= t - first <= b.POLL and not grants & 2
            requests[1].append([first, t, at, mask, full])
        for bit in (1, 2):
            if uq & bit and not (bit == 1 and grants & 1):
                req = server.popleft()
                assert t == req[1] + 20
                requests[bit].append(req)
            if ut & bit:
                item = requests[bit].popleft()
                assert t > item[1] and t - item[2] == 140
                assert item[3] or t - item[1] <= b.CLEAN * 20
                ready[bit].append(item + [t])
    order = []
    for t, lane, issue, ctrl in rec["PATH"]:
        if lane:
            req = ip[lane // 2].popleft() if lane != 1 else None
            order.append((t, lane, req))
        for bit in (1, 2):
            if issue & bit:
                item = t if ctrl & bit else ready[bit].popleft() + [t]
                if not ctrl & bit:
                    assert t > item[-2]
                ip[bit].append(item)
                assert len(ip[bit]) <= 3
    assert not (
        server
        or r
        or rp
        or arm
        or presentations
        or any(requests.values())
        or any(ready.values())
        or any(ip.values())
    )
    times = [t for t, _, _ in order]
    assert len(order) == total and times == sorted(set(times))
    results = []
    for idx, ((eth, lane, item), (cycle, words), (commit,), (sfd, frame)) in enumerate(
        zip(order, rec["LENGTH"], rec["COMMIT"], rec["WIRE"], strict=True)
    ):
        net = 495 + cycle * 20
        end = sfd + 80 * len(frame)
        assert eth < net < commit < sfd < end and words == (len(frame) + 3) // 4
        assert commit - net <= b.BRIDGE and end - commit <= b.WIRE
        assert (
            lane == {0x806: 1, 0x800: 2, 0x86DD: 4}[int.from_bytes(frame[12:14], "big")]
        )
        is_udp = lane != 1 and frame[20 if lane == 4 else 23] == 17
        assert is_udp == isinstance(item, list)
        assert bisect_right(times, net) - idx - 1 <= 5
        if not is_udp:
            if lane == 1:
                assert net - eth <= b.ARP
            else:
                assert item < eth and net - item <= b.IP
                assert idx + 1 - bisect_right(times, item) <= b.IN_IP
            continue
        offer, grant, last, mask, full, pub, issued = item
        assert (
            grant < last < pub < issued < eth
            and net - pub <= b.UDP
            and net - issued <= b.IP
        )
        assert idx + 1 - bisect_left(times, pub + 20) <= b.AT_PORT
        assert idx + 1 - bisect_right(times, issued) <= b.IN_IP
        after = 0
        base = 54 if lane == 4 else 34
        poll = int.from_bytes(frame[base + 2 : base + 4], "big") == 123
        assert poll == bool(mask)
        if poll:
            kind = "poll4"
            assert lane == 2 and net - grant <= b.PROBE
            returned, bits = anchors.popleft()
            after = returned - last
            assert (
                bits == mask
                and sfd < returned <= end + b.RETURN
                and 0 < after < b.TIMEOUT // 2
            )
        else:
            assert net - grant <= b.REPLY
            kind = (
                "signed" if len(frame) == (134 if lane == 4 else 114) else "ntp"
            ) + ("6" if lane == 4 else "4")
        assert offer <= grant and last + 7 * 20 + b.UDP + b.BRIDGE + b.WIRE >= end
        delays = [
            grant - offer,
            pub - grant,
            pub - last,
            issued - pub,
            eth - issued,
            net - eth,
            net - grant,
            commit - grant,
            sfd - grant,
            end - grant,
            end - last,
        ]
        results.append([name, idx, kind, full, after, *delays])
    assert not anchors
    return results


def write(path, title, rows):
    with path.open("w") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(title)
        writer.writerows(rows)


def main(path, out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    rows = []
    count = 0
    for base, jobs in ((path, prior["jobs"]), (path / "locked", prior["locked_jobs"])):
        for job in jobs():
            lines = prior["read"](base / "compact", job[0])
            assert lines == prior["read"](base / "sfd", job[0]), job[0]
            rows.extend(analyze(lines, job))
            count += 1
    print(count, "cases", len(rows), "UDP datagrams per profile")
    summary = []
    for kind in sorted({r[2] for r in rows}):
        sample = [r[3:] for r in rows if r[2] == kind]
        summary.append(
            [
                kind,
                len(sample),
                sum(x[0] for x in sample),
                *map(max, list(zip(*sample, strict=True))[1:]),
            ]
        )
    times = ["anchor_after_arm_ns"] + [key + "_ns" for key in columns]
    write(out / "maxima.csv", ["mode", "count", "grants_when_full", *times], summary)
    write(
        out / "polls.csv",
        ["case", "index", "mode", "full", *times],
        [r for r in rows if r[2] == "poll4"],
    )
    write(
        out / "longest.csv",
        ["case", "index", "mode", "full", *times],
        [max((r for r in rows if r[2] == s[0]), key=lambda r: r[-2]) for s in summary],
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
