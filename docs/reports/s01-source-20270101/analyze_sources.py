#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Correlate individual RX gaps with tail writes and the actual eligibility windows."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-idle-20270101"))
from measure import audit, intervals, measure, read, require
from streams import cases


def write(path, rows):
    with path.open("w") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def echoes(case, lines, events):
    name, plan, _, _, phase, _ = case
    _, records = audit((name, plan, phase), lines)
    for family in ("4", "6"):
        times = [
            t
            for start, end in intervals(events["MISS" + family])
            for t in range(start, end, 20)
        ]
        remaining = len(times)
        for (
            label,
            idx,
            fam,
            size,
            start,
            grant,
            _,
            lag,
            stop,
            count,
            held,
            waiting,
            _,
        ) in records:
            if fam != family:
                continue
            buffer = grant + lag
            gaps = [t for t in times if start <= t < grant + stop]
            require(len(gaps) == count, label, idx)
            remaining -= count
            late = [t for t in gaps if t >= grant + 7865 * 20]
            require(not late, label, idx, "late miss")
            yield {
                "case": label,
                "rx": idx,
                "ip": fam,
                "bytes": size,
                "waiting": waiting,
                "held": held,
                "missing": count,
                "after_buffer": sum(t >= buffer for t in gaps),
                "last_after_buffer_ns": max(gaps) - buffer if gaps else "",
                "last_after_grant_ns": max(gaps) - grant if gaps else "",
                "late": len(late),
            }
        require(remaining == 0, name, family)


def main(compact, sfd, work):
    totals = []
    details = []
    old = []
    for case in cases():
        name = case[0]
        lines = read(compact / "suite", name)
        require(lines == read(sfd / "suite", name), name, "profiles")
        row = measure(case, lines)
        old.append(row)
        events = defaultdict(list)
        for line in lines:
            tag, *data = line.split()
            if tag in ("WHY", "MISS4", "MISS6"):
                events[tag].append(tuple(map(int, data)))
        (values,) = events["WHY"]
        header = [
            "raw_absent",
            "local",
            "headers",
            "client",
            "echo4",
            "echo6",
            "eligible_gaps",
            "eligible_rx",
        ]
        totals.append({"case": name, **dict(zip(header, values, strict=True))})
        require(
            values[-2] == row["no_header"] + row["no_payload"] + row["prefix"],
            name,
            "accounting",
        )
        if name.startswith(("line", "queue")):
            details.extend(echoes(case, lines, events))
    work.mkdir()
    write(work / "prior.csv", old)
    require(
        (work / "prior.csv").read_bytes()
        == (HERE.parent / "s01-idle-20270101/cases.csv").read_bytes(),
        "regression",
    )
    write(work / "causes.csv", totals)
    write(work / "tails.csv", details)
    print("profiles agree, prior regression PASS")
    for group in ("line", "queue", "natural", "poll", ""):
        rows = [r for r in totals if r["case"].startswith(group)]
        print(
            group or "all",
            len(rows),
            *(f"{k}={sum(r[k] for r in rows)}" for k in header),
        )
    for f in ("4", "6"):
        rows = [r for r in details if r["ip"] == f]
        print(
            "echo",
            f,
            len(rows),
            "with misses",
            sum(r["missing"] > 0 for r in rows),
            *(
                f"{k}={fn(r[k] for r in rows if r[k] != '')}"
                for k in [
                    "missing",
                    "after_buffer",
                    "last_after_buffer_ns",
                    "last_after_grant_ns",
                    "late",
                ]
                for fn in [max if k.startswith("last") else sum]
            ),
            "max misses after buffer",
            max(r["after_buffer"] for r in rows),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
