#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""E2. Connect a saved T2, the barrier and the dates used for a later response."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
cache = runpy.run_path(str(HERE.parents[2] / "p02-cache-20261231/prove.py"))


def model(top):
    unit, rtl = cache["server"](top.read_text(), set())
    spec = (HERE.parent / "fence.svh").read_text() + (HERE / "live.svh").read_text()
    if spec.count("assume (") != 1:
        raise ValueError("review half-era assumption")
    return unit, cache["once"](rtl, "endmodule", spec + "\nendmodule")


def main(compact, sfd, work):
    for name, src in (("compact", compact), ("sfd", sfd)):
        unit, rtl = model(src)
        cache["run"](work / name, rtl, depth=4, unit=unit)
        smt = (work / name / "test/model/design_smt2.smt2").read_text()
        print("assertions", smt.count("; yosys-smt2-assert "))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
