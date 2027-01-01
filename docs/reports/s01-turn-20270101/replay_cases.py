#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the exact access campaign plus phase and concurrency checks."""

import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-access-20270101"))
import cases


def locked_jobs():
    for phase in (1, 8, 19, 30):
        for kind in cases.profiles:
            for tag, control in [
                ("arp", ["arp"]),
                ("short4", ["short4"]),
                ("short6", ["short6"]),
                ("mix", ["arp", "short4", "short6"]),
            ]:
                yield (
                    f"lock-{kind}-{tag}-p{phase}",
                    ["learn"] + ["nd"] * 770 + [kind] * 4 + control + [kind] * 4,
                    -1,
                    phase,
                )


def jobs():
    yield from cases.jobs()
    for phase in (1, 8, 19, 30):
        for kind in ("signed6", "signed4"):
            for tag, control in [
                ("many", ["arp", "short4", "short6"] * 3),
                ("large", ["long4", "long6", "arp"]),
            ]:
                yield (
                    f"{kind}-{tag}-p{phase}",
                    ["learn"] + ["nd"] * 770 + [kind] * 50 + control + [kind] * 32,
                    -1,
                    phase,
                )


def main(folder):
    with ThreadPoolExecutor(5) as pool:
        for name in pool.map(
            lambda job: cases.run(folder, job),
            locked_jobs() if folder.parent.name == "locked" else jobs(),
        ):
            print(folder.name, name, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
