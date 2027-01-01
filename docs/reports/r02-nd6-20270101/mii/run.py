#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay local ND6 on complete top-level MII ports, with no network I/O."""

import argparse
import csv
import hashlib
import itertools
import os
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from frames import announce, inspect

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
HDL = ROOT / "rtl/hdl"
WAIT = 1 << 26
RATE = 50_000_000
# active slots, NS number answered, solicited NA, NET clocks before expiry
CASES = (
    (4, 1, True, 0),
    (1, 4, True, 0),
    (4, 4, True, 0),
    (1, 4, False, 0),
    (4, 3, True, 448),
)


def events(log, key):
    return [s.split()[1:] for s in log.splitlines() if s.startswith(key + " ")]


def check(log, case, baseline):
    active, answer, solicited, lead = case
    frames = [(int(t), inspect(bytes.fromhex(raw))) for t, raw in events(log, "FRAME")]
    ns = [t for t, kind in frames if kind == "NS"]
    udp = [(t, kind) for t, kind in frames if kind != "NS"]
    assert len(ns) == answer
    assert sorted(slot for _, slot in udp) == list(range(active))
    assert len(udp) == active
    assert all(t2 - t1 >= RATE for t1, t2 in itertools.pairwise(ns))
    ends = [int(t) for _, t in events(log, "END")]
    assert len(ends) == len(ns) and all(t <= sfd for t, sfd in zip(ends, ns))
    assert all(t2 - t1 >= WAIT for t1, t2 in itertools.pairwise(ends))
    opened = [int(t) for t, in events(log, "OPEN")]
    retried = [int(t) for t, in events(log, "RETRY")]
    assert len(opened) == (answer if baseline else 1 + (answer == 4))
    assert len(retried) == (0 if baseline else min(answer - 1, 2))
    assert all(t < end for t, end in zip(sorted(opened + retried), ends))
    ((received, start_timer),) = events(log, "INPUT")
    ((learned, end_timer),) = events(log, "LEARN")
    assert ns[-1] < int(received) < int(learned) < min(t for t, _ in udp)
    if lead:
        assert int(start_timer) == WAIT - lead
        assert int(end_timer) == WAIT - 1
    aborts = events(log, "EXHAUSTED")
    notices = events(log, "NOTICE")
    if answer == 4 and not baseline:
        ((abort, group, waiters),) = aborts
        assert int(abort) - ends[2] == WAIT
        assert int(group, 16) & int(waiters, 16) == int(waiters, 16)
        assert int(waiters, 16) == (1 << active) - 1
        assert sum(int(mask, 16).bit_count() for _, mask in notices) == active
        assert all(int(abort) <= int(t) < ends[3] for t, _ in notices)
        assert ns[2] < int(abort) < opened[1] < ns[3]
    else:
        abort = ""
        assert not notices and not aborts
    ((asks, sent, polls, learns, expired, mask, elapsed, skipped),) = events(log, "SUMMARY")
    assert int(learns) == 1 and int(expired) == len(aborts)
    assert int(sent) == len(ns) and int(polls) == len(udp)
    return [
        active, answer, int(solicited), lead, asks, " ".join(map(str, opened)),
        " ".join(map(str, retried)), " ".join(map(str, ends)), " ".join(map(str, ns)),
        abort, "" if baseline else mask, " ".join(t for t, _ in notices), learned,
        " ".join(f"{slot}@{t}" for t, slot in udp), elapsed, skipped,
    ]


def simulate(work, case, baseline):
    active, answer, solicited, lead = case
    path = work / f"{active}-{answer}-{int(solicited)}-{lead}"
    path.mkdir()
    (path / "na.hex").write_text(announce(solicited).hex(" ") + "\n")
    result = subprocess.run(
        [
            "vvp", str(work / "sim"), f"+active={active}",
            f"+answer={answer}", f"+lead={lead}",
        ],
        cwd=path, text=True, capture_output=True, timeout=150, check=False,
    )
    try:
        result.check_returncode()
        return check(result.stdout, case, baseline)
    except (AssertionError, ValueError, subprocess.CalledProcessError):
        print(f"Case {case} failed:\n{result.stdout}{result.stderr}", file=sys.stderr)
        raise


def replay(top, workers, baseline):
    code = top.read_bytes()
    digest = hashlib.sha256(code).hexdigest()
    if (b"nd_unreachable" in code) == baseline:
        raise ValueError("use --before only for the previous profile")
    with tempfile.TemporaryDirectory(dir=ROOT / "out") as name:
        work = Path(name)
        env = dict(os.environ, TMPDIR=name)
        subprocess.run(
            [
                "iverilog", "-g2012", "-s", "nd6_tb", "-o", "sim",
                *(["-DBASELINE"] if baseline else []),
                HERE / "nd6.sv", top,
                *(HDL / f"arty_debug_{k}.v" for k in ("load", "sfd", "peers", "samples", "uart")),
            ],
            cwd=work, check=True, timeout=60, env=env,
        )
        cases = CASES[:3] if baseline else CASES
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return [(digest, *row) for row in pool.map(
                lambda case: simulate(work, case, baseline), cases
            )]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--before", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("top", type=Path, nargs="+")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow([
        "sha256", "slots", "answer_at_ns", "solicited", "lead_cycles", "missed_lookups",
        "open", "retry", "ns_end", "ns_sfd", "exhausted", "notice_mask", "notice_cycles",
        "learned", "slot_at_poll_sfd",
        "elapsed_cycles", "skipped_cycles",
    ])
    for src in args.top:
        writer.writerows(replay(src.resolve(), args.workers, args.before))
        sys.stdout.flush()
