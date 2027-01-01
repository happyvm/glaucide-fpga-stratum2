#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay IPv6 neighbor transitions on complete split-clock tops through MII."""

import argparse
import csv
import hashlib
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from vectors import (
    CASES,
    DIRECT,
    MIXED,
    OTHER,
    ROUTER,
    SECONDARY,
    SERVERS,
    SHARED,
    A,
    B,
    C,
    classify,
    vectors,
)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
SECOND = 50_000_000
COLUMNS = (
    "profile",
    "sha256",
    "scenario",
    "margin",
    "first_s",
    "update_rx_net",
    "mac_after",
    "stale_after",
    "router_after",
    "poll_macs",
    "poll_sfd_net",
    "server_reply_sfd_net",
    "na_reply_sfd_net",
    "ns_sfd_net",
    "resolution_rx_net",
    "no_route_net",
    "elapsed_net",
    "skipped_net",
)


def simulate(binary, work, name, margin):
    case = CASES[name]
    dest = work / f"{binary.name}-{name}-{margin}"
    dest.mkdir()
    (dest / "input.hex").write_text(vectors(case).hex(" ") + "\n")
    with (dest / "events").open("w") as log:
        subprocess.run(
            [
                "vvp",
                binary,
                f"+goal={case.goal}",
                f"+early={int(case.early)}",
                f"+kind={case.topology}",
                f"+margin={margin}",
            ],
            cwd=dest,
            stdout=log,
            check=True,
            timeout=180,
        )
    return (dest / "events").read_text()


def check(log, case):
    def rows(name):
        return [s.split()[1:] for s in log.splitlines() if s.startswith(name + " ")]

    def times(name):
        return [int(row[0]) for row in rows(name)]

    def string(values):
        return " ".join(map(str, values))

    shared = case.topology == SHARED
    other = case.topology == OTHER
    count = 4 if shared else 1
    frames = [(int(t), *classify(bytes.fromhex(raw))) for t, raw in rows("FRAME")]

    def sent(kind):
        return [time for time, k, _, _ in frames if k == kind]

    def contents(kind):
        return [(ip, mac) for _, k, ip, mac in frames if k == kind]

    ((elapsed, skipped, n_ns, polls),) = rows("SUMMARY")
    assert int(polls) == len(sent("poll")) == case.goal and 0 < int(skipped) < int(
        elapsed
    )
    assert int(n_ns) == len(sent("NS")) == 1 + (case.resolve or other)
    assert len(sent("server")) == int(case.server)
    assert all(
        t < ack < t + 10 for t, ack in zip(sent("NS"), times("ACK"), strict=True)
    )
    assert all(
        t < stamp < t + 500
        for t, stamp in zip(sent("poll"), times("STAMP"), strict=True)
    )

    inputs = ([4, 5, 6] if case.unknown else []) + [0, 1]
    if case.server:
        inputs.append(3)
    if case.incomplete_retry:
        inputs.append(8)
    if case.resolve or other:
        inputs.append(2)
    if case.host_again:
        inputs.append(7)
    assert inputs == [int(index) for _, index in rows("INPUT")]
    after = {int(row[1]): row[2:] for row in rows("AFTER")}
    state = {int(row[1]): row[2:] for row in rows("STATE")}
    assert list(after) == list(state) == inputs
    ndp = [i for i in inputs if i != 3]
    checks = dict(zip(ndp, ([int(v) for v in row] for row in rows("RX")), strict=True))
    update = checks[1][0]
    assert checks[1][1:] == [
        int(case.msg == "NA"),
        int(other),
        0,
        int(case.msg == "NS"),
        int(case.mac is not None),
    ]
    assert after[0] == ["0", A.hex(), str(int(case.provisional)), "1"]
    assert after[1][1:] == [
        case.new_mac.hex(),
        str(int(case.stale)),
        str(int(case.router)),
    ]
    assert state[0][:5] == ["0", "1", "0", "1", ROUTER.hex()]
    assert state[1][:5] == [str(int(other)), "1", "0", "1", ROUTER.hex()]
    assert rows("CACHE") == [
        [str(checks[0][0] + 2), "1", "0", A.hex(), str(int(case.provisional)), "1"]
    ]
    if case.unknown:
        for index in (4, 5, 6):
            assert state[index][:4] == ["1", "0", "0", "0"]
        assert checks[4][1:] == [1, 1, 0, 0, 1]
        assert checks[5][1:] == [0, 1, 0, 1, 1]
        assert checks[6][1:] == [1, 1, 0, 0, 0]
    expected_na = [(SECONDARY, C)] if case.unknown else []
    if case.msg == "NS":
        expected_na.append((ROUTER, case.mac or B))
        assert update < sent("NA")[-1] < sent("poll")[-1]
    assert contents("NA") == expected_na
    if case.server:
        assert update < sent("server")[0] < sent("poll")[1]
    expected_writes = [[str(checks[0][0] + 1), "0"]]
    if case.new_mac != A:
        expected_writes.append([str(update + 1), "0"])
    if other:
        expected_writes.append([str(checks[2][0] + 1), "1"])
        assert state[2] == ["0", "1", "1", "2", ROUTER.hex(), SECONDARY.hex()]
    if case.resolve:
        assert sent("NS")[1] - sent("NS")[0] >= SECOND
        assert state[2][:5] == state[0][:5]
        if case.incomplete_retry:
            assert after[8] == ["0", A.hex(), "0", "1"]
            assert state[8][:5] == ["1", "1", "0", "1", ROUTER.hex()]
            assert checks[8][1:] == [1, 1, 0, 0, 0]
            assert sent("NS")[1] < checks[8][0] < checks[2][0]
        if case.host_again:
            assert after[2] == ["0", A.hex(), "0", "0"]
            assert after[7][1:] == [B.hex(), "1", "1"]
            assert checks[7][1:] == [1, 0, 0, 0, 1]
            assert state[7][:5] == state[0][:5]
            assert checks[2][0] < times("RETIRED")[0] < checks[7][0] < sent("poll")[1]
            assert [v[1] for v in rows("RETIRED")] == ["1"]
        else:
            assert after[2] == ["0", B.hex(), "0", "1"]
        expected_writes.append([str(checks[7 if case.host_again else 2][0] + 1), "0"])
    assert rows("WRITE") == expected_writes
    assert len(rows("RETIRED")) == int(case.host_again)
    resolutions = [0, 2] if case.resolve or other else [0]
    targets = [ROUTER] + ([ROUTER] if case.resolve else [SECONDARY] if other else [])
    assert [ip for ip, _ in contents("NS")] == targets
    assert all(checks[i][1:] == [1, 1, 1, 0, 1] for i in resolutions)
    assert rows("RESULT") == [
        [str(checks[i][0]), "1", ip.hex()]
        for i, ip in zip(resolutions, targets, strict=True)
    ]
    assert all(
        start < checks[i][0] for i, start in zip(resolutions, sent("NS"), strict=True)
    )

    first = 0 if case.early else count
    dates = sent("poll")
    assert all((time < update) == (i < first) for i, time in enumerate(dates))
    dests = [ROUTER] if case.topology == DIRECT else SERVERS[:count]
    expected = [(ip, A) for ip in dests] if not case.early else []
    if other:
        assert sent("NS")[1] < update < checks[2][0] < dates[1]
        expected += [(SECONDARY, C), (SERVERS[0], B), (SECONDARY, C)]
    elif case.topology == MIXED:
        assert update < dates[1] < sent("NS")[1] < checks[2][0] < dates[2]
        expected += [(ROUTER, A), (SERVERS[0], B), (ROUTER, B)]
    else:
        if case.resolve:
            assert update < sent("NS")[1] < checks[2][0] < dates[first]
        expected += [
            (dests[i % count], B if case.resolve else case.new_mac)
            for i in range(case.goal - first)
        ]
    assert contents("poll") == expected

    # Correlate lookups to packets after checking the wire destinations.
    # A cached host that lost router status is a cache hit but cannot be
    # used to send a packet off-link. Its lookup remains visible.
    lookups = rows("LOOK")
    assert sum(hit == "0" for _, hit, *_ in lookups) == 1 + other
    hits = [
        (int(t), bytes.fromhex(mac))
        for t, hit, age, mac, stale in lookups
        if hit == "1"
    ]
    for current, (_, mac) in zip(dates, expected, strict=True):
        candidates = [
            i
            for i, (time, addr) in enumerate(hits)
            if 0 < current - time < 200 and addr == mac
        ]
        assert len(candidates) == 1
        hits.pop(candidates[0])
    assert len(hits) == int(case.resolve) + int(case.host_again)
    if case.resolve:
        assert update < hits[0][0] < sent("NS")[1] and hits[0][1] == A
    if case.host_again:
        assert hits[1] == (times("RETIRED")[0] - 1, A)
    macs = "".join({A: "A", B: "B", C: "C"}[mac] for _, mac in contents("poll"))
    return (
        int(not case.provisional),
        update,
        *after[1][1:],
        macs,
        string(dates),
        string(sent("server")),
        string(sent("NA")),
        string(sent("NS")),
        string(times("RESULT")),
        string(times("RETIRED")),
        elapsed,
        skipped,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("work", type=Path, help="empty temporary directory below out/")
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument(
        "--recheck", action="store_true", help="reuse previous local simulator logs"
    )
    args = parser.parse_args()
    work = args.work.resolve()
    if not __debug__ or not work.is_relative_to(ROOT / "out") or not work.is_dir():
        parser.error("use an existing work directory below out/ and enable assertions")
    if not args.recheck and any(work.iterdir()):
        parser.error("use an empty work directory")
    digests = {}
    for name, folder in (("compact", "rtl"), ("sfd", "synth/rtl")):
        top = args.profiles / folder / "arty_top.v"
        digests[name] = hashlib.sha256(top.read_bytes()).hexdigest()
        if not args.recheck:
            subprocess.run(
                [
                    "iverilog",
                    "-g2012",
                    "-s",
                    "cache_tb",
                    "-o",
                    work / name,
                    HERE / "cache.sv",
                    top,
                    *(
                        ROOT / f"rtl/hdl/arty_debug_{k}.v"
                        for k in ("load", "sfd", "peers", "samples", "uart")
                    ),
                ],
                check=True,
                timeout=90,
            )
            (work / f"{name}.sha256").write_text(digests[name])
        else:
            assert (work / f"{name}.sha256").read_text() == digests[name]

    def run(job):
        case, margin, name = job
        if args.recheck:
            directory = work / f"{name}-{case}-{margin}"
            assert bytes.fromhex((directory / "input.hex").read_text()) == vectors(
                CASES[case]
            )
            log = (directory / "events").read_text()
        else:
            log = simulate(work / name, work, case, margin)
        try:
            return check(log, CASES[case])
        except Exception as e:
            raise AssertionError(job) from e

    jobs = [
        (case, margin, name)
        for case in CASES
        for margin in (40, 64)
        for name in digests
    ]
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(COLUMNS)
    reference = {}
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for (case, margin, name), row in zip(jobs, pool.map(run, jobs), strict=True):
            assert reference.setdefault(case, row[:-1]) == row[:-1]
            writer.writerow((name, digests[name], case, margin, *row))


if __name__ == "__main__":
    main()
