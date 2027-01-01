#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the complete tops with continuous TX after the optional initial hold."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-top-20270101"))
from campaign import jobs
from traffic import run


def cases():
    return [case for case in jobs() if not case[-1]]


def task(args):
    root, case = args
    name, *params = case
    run(root / "obj/Vroute_top_tb", root / "suite" / name, *params)
    return name


if __name__ == "__main__":
    with ThreadPoolExecutor(8) as pool:
        for name in pool.map(
            task,
            ((Path(root).resolve(), case) for root in sys.argv[1:] for case in cases()),
        ):
            print(name)
