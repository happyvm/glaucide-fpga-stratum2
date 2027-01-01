#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Consecutive windows on the real router with synthetic, serialized completions."""

import csv
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "tx-admission-20261230/proof"
WINDOW = 16384


def cost(length):
    return 40 + length * 2


FOUR = (64, 94, 1518, 1518)
ARRIVAL = sum(map(cost, FOUR))
# Previous work only. Charge the four new grants separately at every opening.
INITIAL = 88 + 30 + 1044 * 8 + 86 * 40 + 27 * cost(1518)


def bound(idle):
    excess = WINDOW // 2 - ARRIVAL - idle
    return INITIAL // excess + 1 if excess > 0 else None


def generate(count, lengths):
    # The independent reference counts a completion when the corresponding
    # serialized slot ends. In the actual top finished is upstream of the MAC.
    deadlines = []
    stop = 0
    for _ in range(count):
        stop += 2 * cost(1518)
        deadlines.append(stop)
    start = 0
    while True:
        for length in lengths:
            stop += 2 * cost(length)
            deadlines.append(stop)
        if stop + 1 < start + WINDOW:
            break
        start += WINDOW
    return deadlines, stop + 1


def main(compact, sfd, work, out):
    route = runpy.run_path(str(BASE / "run.py"))["extract"]
    rtl = route(compact)
    if rtl != route(sfd) or not __debug__:
        raise ValueError("profiles")
    work.mkdir()
    prefix = (
        (BASE / "rounds.sv")
        .read_text()
        .split("  integer n,i,count,interval,k,words;")[0]
    )
    tb = [rtl, prefix, "integer n; initial begin"]
    rows = []
    for count, lengths in [
        (2, FOUR),
        (4, (64, 94, 1517, 1516)),
        (8, (64, 94, 1411, 1518)),
        (12, (64, 94, 1518, 1518)),
    ]:
        deadlines, stop = generate(count, lengths)
        tb.append(f"clear(); request=0; repeat({count}) tick(4,0,0,0); request=1;")
        # Generate runs of quiet edges, plus individual grants and completions.
        last = 0
        for tick in sorted(set(range(0, stop, WINDOW)) | set(deadlines) | {stop}):
            if tick > last:
                tb.append(f"repeat({tick - last}) tick(0,0,1,0);")
            opening = tick % WINDOW == 0
            tb.append(
                f"tick({29 * opening},{int(tick in deadlines)},{int(not opening)},{int(tick == stop)});"
            )
            last = tick + 1
        tb.append(
            f'if (taken!=1 || debt!=1 || ends!={len(deadlines)}) $fatal(1,"accounting");'
        )
        tb.append(f'$display("initial {count} accepted %0d",edge_no-{count + 1});')
        rows.append([count, *lengths, len(deadlines), stop // WINDOW, stop])
    tb.append("end endmodule")
    (work / "test.sv").write_text("\n".join(tb))
    subprocess.run(
        ["iverilog", "-g2012", "-s", "rounds", "-o", "test", "test.sv"],
        check=True,
        cwd=work,
    )
    subprocess.run(["vvp", "test"], check=True, cwd=work)
    with out.open("w", newline="") as stream:
        csv.writer(stream, lineterminator="\n").writerows(
            [
                [
                    "prior",
                    "arp",
                    "poll4",
                    "control4",
                    "control6",
                    "finishes",
                    "missed_windows",
                    "take_net",
                ],
                *rows,
            ]
        )
    print("initial, arrivals, surplus in TX", INITIAL, ARRIVAL, WINDOW // 2 - ARRIVAL)
    for idle in (0, 512, 1024, 1644):
        print(
            "average idle TX",
            idle,
            "first excluded number of consecutive missed windows",
            bound(idle),
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
