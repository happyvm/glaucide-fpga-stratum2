#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Trigger the four timers together after learning the IPv4 gateway on simulated pins."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent / "s01-access-20270101"))
import cases


def jobs():
    for phase in (8, 19):
        plan = ["learn"] + ["nd"] * 770
        due = 3000 + 336 + 440 * 760
        yield f"nd-770-{phase}", plan, due, phase
        yield f"run-770-{phase}", plan, 3000 + 336 + 408 * 760, phase
        for nd in (0, 770):
            for token in ("ntp4", "signed6"):
                plan = ["learn"] + ["nd"] * nd + [token] * 100
                due = 3000 + 336 + 440 * nd + 50 * (cases.profiles[token] + 20) * 4
                yield f"{token}-{nd}-{phase}", plan, due, phase


if __name__ == "__main__":
    dest = Path(sys.argv[1]).resolve()
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(lambda job: cases.run(dest, job), jobs()):
            print(name, flush=True)
