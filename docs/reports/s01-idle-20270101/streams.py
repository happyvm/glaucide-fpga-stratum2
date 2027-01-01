#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the same streams and clocks as the earlier local MII benches."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-mixed-20270101"))
sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
from campaign import jobs as earlier_jobs
from replay import jobs as mixed_jobs
from traffic import run


def cases():
    for name, plan, phase in mixed_jobs():
        yield name, plan, 0, -1, phase, 0
    for row in earlier_jobs():
        if row[0].startswith(("poll", "natural")):
            yield row


def task(args):
    root, (name, *params) = args
    run(root / "obj/Vroute_top_tb", root / "suite" / name, *params)
    return name


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as pool:
        for name in pool.map(
            task,
            ((Path(root).resolve(), case) for root in sys.argv[1:] for case in cases()),
        ):
            print(name)
