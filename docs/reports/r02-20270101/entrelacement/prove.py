#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Single use of the two interleaved records in the generated NET server."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
cache = runpy.run_path(str(HERE.parents[1] / "p02-cache-20261231/prove.py"))
run = cache["run"]
once = cache["once"]


def main(top, work, name):
    unit, rtl = cache["server"](top.read_text(), {cache["MATCH"]})
    rtl = once(rtl, "endmodule", (HERE / f"{name}.svh").read_text() + "\nendmodule")
    run(work, rtl, depth=5, unit=unit)


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
