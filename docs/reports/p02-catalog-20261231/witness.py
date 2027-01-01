#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Module simulation to check activation, separate from the PDR abstraction."""

import subprocess
import sys
from pathlib import Path

from focused import HERE, extract


def simulate(source, work):
    work.mkdir(parents=True)
    _, rtl = extract(source, "server")
    (work / "server.sv").write_text(rtl)
    subprocess.run(
        [
            "iverilog",
            "-g2012",
            "-s",
            "tb",
            "-o",
            "bench",
            "server.sv",
            HERE / "server_tb.sv",
        ],
        check=True,
        cwd=work,
    )
    subprocess.run(["vvp", "bench"], check=True, cwd=work)


if __name__ == "__main__":
    source, work = map(Path, sys.argv[1:])
    simulate(source.read_text(), work)
