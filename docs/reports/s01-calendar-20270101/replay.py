#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive both full designs continuously from the guard threshold to reopening."""

import csv
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "s01-access-20270101"))
from cases import gen


def trial(root, job):
    li, net, sync, ticks = job
    args = [f"+li={li}", f"+pn={net}", f"+ps={sync}", f"+ticks={ticks}"]

    def run(profile):
        folder = root / profile
        exe = folder / "obj/Vcalendar_tb"
        result = subprocess.run(
            [exe, *args, "+words=2036"],
            cwd=root,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            check=False,
            timeout=120,
        )
        if result.returncode:
            raise RuntimeError(profile, job, result.stdout[-320:])
        (line,) = [
            line for line in result.stdout.splitlines() if line.startswith("RESULT ")
        ]
        return list(map(int, line.split()[1:]))

    left, right = run("compact"), run("sfd")
    assert left[:4] == list(job) and left == right
    return left


def main(root):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    data = gen.stream(["ntp4", "signed6"])
    assert data.count("\n") == 2036
    (root / "mii.hex").write_text(data)
    tasks = [
        (li, n, s, ticks)
        for li in (1, 2)
        for n, s in ((5, 15), (5, 5), (5, 18), (8, 15), (8, 18), (8, 19))
        for ticks in (330, 345, 369)
    ]
    write = csv.writer(sys.stdout, lineterminator="\n")
    write.writerow(
        [
            "li",
            "net_phase",
            "sync_phase",
            "advance_sys",
            "fast_close_ns",
            "fast_guard_ns",
            "guard_boundary_ns",
            "boundary_command_ns",
            "command_step_ns",
            "step_epoch_ns",
            "epoch_open_ns",
        ]
    )
    with ThreadPoolExecutor(6) as pool:
        for record in pool.map(lambda job: trial(root, job), tasks):
            write.writerow(record)
            sys.stdout.flush()


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
