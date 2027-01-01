#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure complete MII solicitations, including queued frames across TX pauses."""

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
ROOT = HERE.parents[3]
HDL = ROOT / "rtl/hdl"
sys.path.insert(0, str(HERE.parent / "mii"))
from frames import inspect

SECOND = 1_000_000_000
WAIT = (1 << 26) * 20
# Active upstream slots, NS immediately preceding the pause at the producer,
# first rising TX phase offset, number of omitted TX periods.
CASES = [
    (4, int(hold != 0), phase, hold)
    for phase in (7, 17, 27, 37)
    for hold in (0, 8_554_450, 8_554_451, 8_554_452, 8_554_453)
] + [
    (4, 1, 7, 6_250_000),
    (4, 1, 7, 25_000_000),
    (4, 1, 7, 37_500_000),
    (4, 1, 7, 75_000_000),
    (4, 1, 7, 105_000_000),
    (4, 2, 7, 37_500_000),
    (4, 3, 7, 37_500_000),
    (1, 1, 7, 37_500_000),
]


def events(log, key):
    return [line.split()[1:] for line in log.splitlines() if line.startswith(key + " ")]


def read_trace(case, log):
    active, target, phase, hold = case

    def times(key):
        return [int(t) for t, in events(log, key)]

    end, commit, sfd = map(times, ("END", "COMMIT", "MARK"))
    assert len(end) == len(commit) == len(sfd) == 3
    assert times("RETRY") == [t + WAIT for t in end[:2]]
    assert all(t2 - t1 == WAIT + 520 for t1, t2 in itertools.pairwise(end))
    assert commit == [t + 260 for t in end]
    assert all(c < t for c, t in zip(commit, sfd, strict=True))
    assert all((t - phase - 20) % 40 == 0 for t in sfd)
    # MARK is only an additional cross-check. Decode the D5 from the pins
    # and check the exact length, target, option, ICMPv6 checksum and FCS.
    frames = events(log, "FRAME")
    assert sfd == [int(t) for t, _ in frames]
    assert all(inspect(bytes.fromhex(raw)) == "NS" for _, raw in frames)
    assert len({raw for _, raw in frames}) == 1
    timeout, = times("TIMEOUT")
    assert timeout == end[-1] + WAIT
    assert events(log, "NOTICE") == [[str(timeout + 20), str((1 << active) - 1)]]
    (elapsed, skipped), = events(log, "FINISH")
    assert 0 < int(skipped) < int(elapsed)
    pause = resume = depth = words = 0
    if target:
        pause, = times("PAUSE")
        (raw,) = events(log, "RESUME")
        resume, depth, words = map(int, raw)
        assert end[target - 1] < pause < commit[target - 1]
        assert resume - pause == hold * 40
        assert depth == sum(pause < t < resume for t in commit)
        assert words == 23 * depth and 1 <= depth <= 3
        assert sum(t < pause for t in sfd) == target - 1
        assert all(t < pause or t > resume for t in sfd)
    else:
        assert not events(log, "PAUSE") and not events(log, "RESUME")
    gaps = [b - a for a, b in itertools.pairwise(sfd)]
    assert all(gap >= 8_800 for gap in gaps)
    if not hold:
        assert all(gap == WAIT + 520 for gap in gaps)
    in_time = sum(t < timeout for t in sfd)
    return [
        active, target, phase, hold * 40, pause, resume, depth, words,
        *end, *commit, *sfd, *gaps, timeout, in_time, skipped,
        "BELOW" if min(gaps) < SECOND else "OK",
    ]


def campaign(top, workers):
    with tempfile.TemporaryDirectory(dir=ROOT / "out") as tmp:
        subprocess.run(
            [
                "iverilog", "-g2012", "-s", "spacing_tb", "-o", "sim",
                HERE / "probe.sv", top, HDL / "arty_reset.v",
                *(HDL / f"arty_debug_{k}.v" for k in ("load", "sfd", "peers", "samples", "uart")),
            ],
            cwd=tmp, env=dict(os.environ, TMPDIR=tmp), check=True, timeout=90,
        )

        def run(case):
            active, target, phase, hold = case
            proc = subprocess.run(
                ["vvp", "sim", f"+active={active}", f"+target={target}",
                 f"+phase={phase}", f"+hold={hold}"],
                cwd=tmp, capture_output=True, text=True, timeout=160, check=False,
            )
            try:
                proc.check_returncode()
                return read_trace(case, proc.stdout)
            except (AssertionError, ValueError, subprocess.CalledProcessError):
                print(f"{case}\n{proc.stdout}{proc.stderr}", file=sys.stderr)
                raise

        with ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(run, CASES))


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("compact", type=Path)
    parser.add_argument("sfd", type=Path)
    args = parser.parse_args()
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow([
        "profile", "sha256", "slots", "after_ns_end", "phase_ns", "pause_ns",
        "stop_ns", "restart_ns", "queued", "words",
        "end1_ns", "end2_ns", "end3_ns", "commit1_ns", "commit2_ns", "commit3_ns",
        "sfd1_ns", "sfd2_ns", "sfd3_ns", "gap12_ns", "gap23_ns", "timeout_ns",
        "sfds_before_timeout", "skipped_net_cycles", "spacing_1s",
    ])
    reference = None
    for name, top in (("compact", args.compact), ("sfd", args.sfd)):
        digest = hashlib.sha256(top.read_bytes()).hexdigest()
        rows = campaign(top.resolve(), args.workers)
        assert len(rows) == len(set(CASES)) == 28
        if reference is not None:
            assert rows == reference, "different profiles"
        reference = rows
        writer.writerows([name, digest, *row] for row in rows)
        sys.stdout.flush()


if __name__ == "__main__":
    main()
