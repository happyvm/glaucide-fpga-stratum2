#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Match individual control offers to the committed, emitted ICMPv6 packets."""

import csv
import sys
from collections import Counter, defaultdict, deque
from pathlib import Path
from zlib import crc32

from budget import budgets
from simulate import gen, jobs

from tools.golden import csum

maxima = {r[0]: r[4:] for r in budgets()}


def lines(root, version, name):
    return [
        s
        for s in (root / version / "suite" / name / "events").read_text().splitlines()
        if not s.startswith("- ")
    ]


def frames(records):
    for (time, data), (c,), (t, cap), (u, stamp) in zip(
        records["WIRE"], records["COMMIT"], records["CAP"], records["RET"], strict=True
    ):
        assert cap == stamp and int(c) < int(time)
        frame = bytes.fromhex(data)[8:]
        assert crc32(frame[:-4]) == int.from_bytes(frame[-4:], "little")
        if frame[12:14] != b"\x86\xdd" or frame[20] != 58:
            continue
        body = frame[54:-4]
        assert len(body) == int.from_bytes(frame[18:20], "big")
        assert csum.upper_layer_ok(
            csum.pseudo_header_v6(frame[22:38], frame[38:54], 58, len(body)), body
        )
        yield int(c), int(time) + 80 * len(frame), body


def measure(root, job):
    name, plan, *_ = job
    raw = lines(root, "compact", name)
    assert raw == lines(root, "sfd", name)
    records = defaultdict(list)
    for s in raw:
        tag, *values = s.split()
        if tag == "SOURCE" and len(values) == 3:
            continue  # Final ARP summary from the parent bench.
        records[tag].append(values)
    controls = deque()
    for (source, kind), (pub,), (ie,) in zip(
        records["SOURCE"], records["PUBLISH"], records["IE"], strict=True
    ):
        item = int(source), kind, int(pub), int(ie)
        assert item[0] <= item[2] < item[3]
        controls.append(item)
    counts = Counter(r[1] for r in controls)
    assert counts == {"nd": plan.count("nd"), "echo": plan.count("short6")}
    ((verified,),) = records["ERROR"]
    error = []
    rows = []
    echoes = deque(i for i, token in enumerate(plan) if token == "short6")
    both = {int(t) for (t,) in records["BOTH"]}
    for (mux, sent_error), (front,), (grant,), (commit, fcs, body) in zip(
        records["MUX"], records["IC"], records["GRANT"], frames(records), strict=True
    ):
        m, ic, g = map(int, (mux, front, grant))
        assert m < ic <= g < commit < fcs

        def bound(start, key, actuals=(ic, g, commit, fcs)):
            for actual, limit in zip(actuals, maxima[key], strict=True):
                assert actual - start <= limit

        if int(sent_error):
            assert not error
            source = int(verified)
            kind = "error"
            assert body[:2] == b"\x01\x04" and source < m
            ix = plan.index("error6" if "error6" in plan else "tiny6")
            src, dst = gen.LINK_LOCAL
            packet = gen.udp.UdpDatagram(
                45000 + ix, 124, bytes(1452 if plan[ix] == "error6" else 0)
            ).build(src, dst)
            assert body[8:] == gen.ipv6.IPv6Packet(src, dst, 17, packet).build()[:1232]
            bound(source, "verified")
            error.append(m)
            entry = source + 20
        else:
            source, kind, pub, entry = controls.popleft()
            assert entry <= m
            if kind == "echo":
                assert (
                    body[0] == 129
                    and int.from_bytes(body[6:8], "big") == echoes.popleft()
                )
            else:
                assert body[0] == 136 and body[8:24] == gen.LINK_LOCAL[1]
            bound(source, "echo_available" if kind == "echo" else "ns_reply")
            bound(pub, "ie_publish")
            bound(entry, "ie_head")
        rows.append(
            [
                name,
                kind,
                m - entry,
                ic - source,
                g - source,
                commit - source,
                fcs - source,
                int(m in both),
            ]
        )
    assert not echoes and not controls and error and both.issubset(error)
    return rows


def main(root, out):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    cases = []
    total = []
    for job in jobs():
        rows = measure(root, job)
        total.extend(rows)
        for key in ("nd", "echo", "error"):
            sample = [r[2:] for r in rows if r[1] == key]
            cases.append(
                [job[0], key, len(sample), *map(max, zip(*sample, strict=True))]
            )
    with out.open("w") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            [
                "case",
                "source",
                "count",
                "mux_wait_ns",
                "ic6r_ns",
                "grant_ns",
                "commit_ns",
                "fcs_ns",
                "joint",
            ]
        )
        writer.writerows(cases)
    print(
        "cases controls joint-grants",
        len(cases) // 3,
        len(total),
        sum(row[-1] for row in total),
    )
    for key in ("nd", "echo", "error"):
        sample = [r[2:] for r in total if r[1] == key]
        print(
            key,
            len(sample),
            "max wait / ic6r / grant / commit / FCS (ns)",
            *map(max, zip(*(r[:-1] for r in sample), strict=True)),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
