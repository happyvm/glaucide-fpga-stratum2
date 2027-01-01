#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Pin-only traffic. Force one existing time command for a single SYS cycle."""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path
from typing import NamedTuple

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-access-20270101"))
import cases

MODES = tuple(cases.profiles)
PHASE = (8, 19)
DURATION = 120000


class Job(NamedTuple):
    name: str
    plan: list
    phase: int
    due: int = -1
    stop: int = 0
    step: int = 0
    sign: int = 0
    duration: int = DURATION


def basic():
    for phase, echo in product(PHASE, (0, 1)):
        for mode, extra in [(x, 0) for x in MODES] + [
            ("ntp4", k) for k in range(8, 14)
        ]:
            plan = ["learn"] + ["long6"] * echo + ["signed6", extra, mode]
            yield Job(
                f"pair-{phase}-{echo}-{mode}-{extra}", plan, phase, 4200 + 6152 * echo
            )
    for phase, first in product(PHASE, MODES):
        yield Job(f"ref-{phase}-{first}", ["learn", first, 8000, "signed6"], phase)


def times(path):
    ret = {}
    for line in path.read_text().splitlines():
        if line.startswith(("SFD ", "ADMIT ", "LAST ", "CAP ")):
            key, t, *_ = line.split()
            ret.setdefault(key, []).append(int(t))
    return ret


def shifted(path):
    for phase, first in product(PHASE, MODES):
        ref = times(path / f"ref-{phase}-{first}/events")
        sfd = ref["SFD"][1]
        cap = ref["CAP"][1]
        for label, step in [
            ("rollback", ref["ADMIT"][0] + 20),
            ("route", ref["ADMIT"][0] + 100),
            ("committed", cap - 300),
            ("before", cap - 30),
            ("between", cap - 10),
            ("capture", cap),
            ("after", cap + 10),
        ]:
            for sign in (-1, 1):
                yield Job(
                    f"jump-{phase}-{first}-{label}-{sign:+d}",
                    ["learn", first, 8000, "signed6"],
                    phase,
                    step=step,
                    sign=sign,
                )
        for sign in (-1, 0, 1):
            stop = sfd + 60
            step = (stop // 10) * 10 + 650005 if sign else 0
            yield Job(
                f"full-{phase}-{first}-{sign:+d}",
                [
                    "learn",
                    first,
                    "signed6",
                    "long4",
                    "long6",
                    "long4",
                    "long6",
                    18000,
                    "signed6",
                ],
                phase,
                stop=stop,
                step=step,
                sign=sign,
                duration=900000,
            )
        for second, (label, position), sign in product(
            MODES,
            (
                ("preamble", -6),
                ("sfd", 0),
                ("body", 1),
                ("middle", 80),
                ("last", 2 * cases.profiles[first] - 1),
            ),
            (-1, 0, 1),
        ):
            # Stop on the falling edge after this nibble and step halfway through.
            stop = sfd + position * 40 + 20
            step = (stop // 10) * 10 + DURATION // 2 + 5 if sign else 0
            yield Job(
                f"hold-{phase}-{first}-{second}-{label}-{sign:+d}",
                ["learn", first, second, 8000, "signed6"],
                phase,
                stop=stop,
                step=step,
                sign=sign,
            )


def run(folder, job):
    dest = folder / "suite" / job.name
    dest.mkdir(parents=True)
    data = cases.gen.stream(job.plan)
    (dest / "mii.hex").write_text(data)
    args = [
        folder / "obj/Vresume_tb",
        f"+words={data.count(chr(10))}",
        f"+phase={job.phase}",
        f"+tail={15000 if job.name.startswith('full') else 5200}",
        f"+due={job.due}",
        f"+stop={job.stop}",
        f"+duration={job.duration}",
        f"+step={job.step}",
        f"+sign={job.sign}",
    ]
    with (dest / "events").open("w") as log:
        subprocess.run(
            args, cwd=dest, stdout=log, stderr=subprocess.STDOUT, check=True, timeout=45
        )
    return job.name


def main(folder):
    with ThreadPoolExecutor(5) as pool:
        for generate in (basic(), shifted(folder / "suite")):
            for name in pool.map(lambda x: run(folder, x), generate):
                print(name, flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
