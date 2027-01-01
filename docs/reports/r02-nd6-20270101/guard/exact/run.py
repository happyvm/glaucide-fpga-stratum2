#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the two independent IPv6 resolutions and capture the simulated MII SFDs."""
import argparse
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "mii"))
from frames import announce

PROFILES = ("compact", "sfd")
# The last active guard cycle precedes, coincides with, or follows
# the 464th resolution divider carry. Vary TX by a single 40 ns edge.
ROLLOVER = 464 * (1 << 23)
RESUMES = (
    3_850_000_052, 3_850_000_054, 3_850_000_056,
    ROLLOVER - 50, ROLLOVER - 48, ROLLOVER - 46,
    3_950_000_000,
)
GUARDS = (96, 192)


def replay(work, workers):
    na = work / "na.bin"
    na.write_bytes(announce(False))

    def capture(case):
        profile, resume, guard = case
        dest = work / profile
        with (dest / f"{resume}-{guard}.log").open("w") as log:
            subprocess.run(
                [dest / "obj/Vexact", na, str(resume), str(guard)], stdout=log, check=True
            )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        cases = ((p, r, g) for g in GUARDS for p in PROFILES for r in RESUMES)
        list(pool.map(capture, cases))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profiles", type=Path)
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    for profile, path in zip(PROFILES, ("rtl", "synth/rtl"), strict=True):
        subprocess.run(["bash", HERE / "build.sh", args.profiles / path / "arty_top.v",
                        args.work / profile], check=True)
    replay(args.work, args.workers)
    subprocess.run([sys.executable, "-B", HERE / "check.py", args.work], check=True)
