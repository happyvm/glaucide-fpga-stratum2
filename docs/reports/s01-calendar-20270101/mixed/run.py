#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Offline steps and reservations at the simulated MII pins."""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "s01-access-20270101"))
import cases


def plan(kind):
    pair = ["signed4", "short4", "signed6", "short6"]
    return (
        ["learn"]
        + ["nd"] * 770
        + [kind] * 4
        + ["arp", "short4", "short6"]
        + [kind] * 4
        + [6500]
        + pair
        + [390000]
        + pair
    )


def jobs():
    for li, kind, phase, ticks in product(
        (1, 2), ("signed4", "signed6"), ((5, 15, 8), (8, 18, 19)), (649250, 657800)
    ):
        yield f"{kind}-li{li}-tx{phase[2]}-n{ticks}", li, kind, phase, ticks


def execute(root, job):
    name, li, kind, (net, sync, tx), ticks = job
    work = root / name
    work.mkdir()
    data = cases.gen.stream(plan(kind))
    (work / "mii.hex").write_text(data)
    for profile in ("compact", "sfd"):
        args = [
            root / profile / "obj/Vcalendar_tb",
            f"+words={data.count(chr(10))}",
            f"+pn={net}",
            f"+ps={sync}",
            f"+pt={tx}",
            f"+ticks={ticks}",
            f"+li={li}",
        ]
        with (work / profile).open("w") as log:
            subprocess.run(
                args,
                cwd=work,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
                timeout=140,
            )
    return name


if __name__ == "__main__":
    with ThreadPoolExecutor(5) as pool:
        for name in pool.map(
            lambda job: execute(Path(sys.argv[1]).resolve(), job), jobs()
        ):
            print(name, flush=True)
