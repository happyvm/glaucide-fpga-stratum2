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

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[4]
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import announce, inspect

HDL = ROOT / "rtl/hdl"
WAIT = 1 << 26
# slots, NS count, S flag, lead in NET cycles, NS held, pause in NET cycles, early NA
CASES = (
    (4, 1, True, 0, 0, 0, False),
    (1, 4, True, 0, 0, 0, False),
    (4, 4, True, 0, 0, 0, False),
    (1, 4, False, 0, 0, 0, False),
    (4, 3, True, 448, 0, 0, False),
    (4, 1, True, 0, 1, 210_000_000, False),
    (4, 4, True, 0, 3, 75_000_000, False),
    (4, 1, False, 0, 1, 5_000, True),
)


def events(log, key):
    return [s.split()[1:] for s in log.splitlines() if s.startswith(key + " ")]


def check(log, case):
    active, answer, solicited, lead, target, hold, early = case
    frames = [(int(t), inspect(bytes.fromhex(raw))) for t, raw in events(log, "FRAME")]
    ns = [t for t, kind in frames if kind == "NS"]
    udp = [(t, kind) for t, kind in frames if kind != "NS"]
    assert len(ns) == answer
    assert sorted(slot for _, slot in udp) == list(range(active))
    assert len(udp) == active
    assert all(t2 - t1 >= WAIT for t1, t2 in itertools.pairwise(ns))
    ends = [int(t) for _, t in events(log, "END")]
    launch = [int(t) for _, t in events(log, "LAUNCH")]
    assert len(ends) == len(ns) == len(launch)
    assert all(t < sfd < c for t, sfd, c in zip(ends, ns, launch))
    if target:
        ((pause,),) = events(log, "PAUSE")
        ((resume,),) = events(log, "RESUME")
        assert ends[target - 1] < int(pause) < int(resume) < ns[target - 1]
        assert int(resume) - int(pause) == hold
    else:
        pause = resume = ""
        assert not events(log, "PAUSE") and not events(log, "RESUME")
    opened = [int(t) for (t,) in events(log, "OPEN")]
    retried = [int(t) for (t,) in events(log, "RETRY")]
    assert len(opened) == 1 + (answer == 4)
    assert retried == [t + WAIT for t in launch[: min(answer - 1, 2)]]
    assert all(t < end for t, end in zip(sorted(opened + retried), ends))
    ((received, start_timer),) = events(log, "INPUT")
    ((learned, end_timer),) = events(log, "LEARN")
    assert int(learned) < min(t for t, _ in udp)
    if early:
        assert (
            not solicited
            and int(pause) <= int(received) < int(learned) < int(resume) < ns[0]
        )
    else:
        assert ns[-1] < int(received) < int(learned)
    if lead:
        assert int(start_timer) == WAIT - lead
        assert int(end_timer) == WAIT - 1
    aborts = events(log, "EXHAUSTED")
    notices = events(log, "NOTICE")
    if answer == 4:
        ((abort, group, waiters),) = aborts
        assert int(abort) - launch[2] == WAIT
        assert int(group, 16) & int(waiters, 16) == int(waiters, 16)
        assert int(waiters, 16) == (1 << active) - 1
        ((notice, failed),) = notices
        assert int(failed, 16) == int(waiters, 16)
        assert int(notice) == int(abort) + 1
        assert ns[2] < int(abort) < opened[1] < ns[3]
    else:
        abort = ""
        assert not notices and not aborts
    ((asks, sent, polls, learns, expired, mask, elapsed, skipped),) = events(
        log, "SUMMARY"
    )
    assert int(learns) == 1 and int(expired) == len(aborts)
    assert int(sent) == len(ns) and int(polls) == len(udp)
    return [
        active,
        answer,
        int(solicited),
        int(early),
        lead,
        asks,
        " ".join(map(str, opened)),
        " ".join(map(str, retried)),
        " ".join(map(str, ends)),
        " ".join(map(str, ns)),
        " ".join(map(str, launch)),
        target,
        pause,
        resume,
        abort,
        mask,
        " ".join(t for t, _ in notices),
        learned,
        " ".join(f"{slot}@{t}" for t, slot in udp),
        elapsed,
        skipped,
    ]


def simulate(work, case):
    active, answer, solicited, lead, target, hold, early = case
    path = work / f"{active}-{answer}-{int(solicited)}-{lead}-{target}-{hold}"
    path.mkdir()
    (path / "na.hex").write_text(announce(solicited).hex(" ") + "\n")
    result = subprocess.run(
        [
            "vvp",
            str(work / "sim"),
            f"+active={active}",
            f"+answer={answer}",
            f"+lead={lead}",
            f"+target={target}",
            f"+hold={hold}",
            f"+early={int(early)}",
        ],
        cwd=path,
        text=True,
        capture_output=True,
        timeout=150,
        check=False,
    )
    try:
        result.check_returncode()
        return check(result.stdout, case)
    except (AssertionError, ValueError, subprocess.CalledProcessError):
        print(f"Case {case} failed:\n{result.stdout}{result.stderr}", file=sys.stderr)
        raise


def replay(top, workers):
    code = top.read_bytes()
    digest = hashlib.sha256(code).hexdigest()
    if b"nd_launch" not in code:
        raise ValueError("the top must support NS confirmation")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        env = dict(os.environ, TMPDIR=name)
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "nd6_tb",
                "-o",
                "sim",
                HERE / "nd6.sv",
                top,
                *(
                    HDL / f"arty_debug_{k}.v"
                    for k in ("load", "sfd", "peers", "samples", "uart")
                ),
            ],
            cwd=work,
            check=True,
            timeout=60,
            env=env,
        )
        with ThreadPoolExecutor(max_workers=workers) as pool:
            return [
                (digest, *row)
                for row in pool.map(lambda case: simulate(work, case), CASES)
            ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("top", type=Path, nargs="+")
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(
        [
            "sha256",
            "slots",
            "ns_count",
            "solicited",
            "early_na",
            "lead_cycles",
            "missed_lookups",
            "open",
            "retry",
            "ns_end",
            "ns_sfd",
            "confirmed",
            "held_ns",
            "pause",
            "resume",
            "exhausted",
            "notice_mask",
            "notice_cycles",
            "learned",
            "slot_at_poll_sfd",
            "elapsed_cycles",
            "skipped_cycles",
        ]
    )
    for src in args.top:
        writer.writerows(replay(src.resolve(), args.workers))
        sys.stdout.flush()
