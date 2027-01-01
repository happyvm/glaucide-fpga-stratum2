#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolated generated client, at the pre-RATE and post-RATE deadlines."""

import csv
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / "discipline-20261230/loss/producer.sv"


def main(top, baseline):
    if not __debug__:
        raise RuntimeError("enable assertions")
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        code, _ = BASE.read_text().split("    // Record a first DENY")
        code = code.replace(
            ".stamp_present(ack),", ".stamp_present(ack),.tx_period(1'b0),"
        )
        (work / "test.sv").write_text(code + (HERE / "single.svh").read_text())
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "producer",
                "-o",
                "sim",
                top.resolve(),
                "test.sv",
            ],
            check=True,
            cwd=work,
        )
        writer = csv.writer(sys.stdout, lineterminator="\n")
        writer.writerow(["peer", "phase", "next_poll_s"])
        for peer in range(4):
            observed = []
            for phase in range(8):
                proc = subprocess.run(
                    ["vvp", "sim", f"+peer={peer}", f"+phase={phase}"],
                    cwd=work,
                    timeout=10,
                    capture_output=True,
                    text=True,
                    check=True,
                )
                (row,) = [
                    line
                    for line in proc.stdout.splitlines()
                    if line.startswith("SENT ")
                ]
                elapsed = int(row.split()[1])
                observed.append(elapsed)
                writer.writerow([peer, phase, elapsed])
            assert sorted(observed) == (
                [16] * 2 + [32] * 6 if baseline else [32] * 8
            ), observed


if __name__ == "__main__":
    main(Path(sys.argv[1]), "--baseline" in sys.argv[2:])
