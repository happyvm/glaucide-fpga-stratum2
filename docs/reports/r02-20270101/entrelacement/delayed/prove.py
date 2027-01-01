#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compose the temporal barrier and the two-way tracker on one identity."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
cache = runpy.run_path(str(HERE.parents[2] / "p02-cache-20261231/prove.py"))
once = cache["once"]


def model(top):
    unit, rtl = cache["server"](top.read_text(), {cache["MATCH"]})
    fence = (HERE.parent / "fence.svh").read_text()
    consume = (HERE.parent / "consume.svh").read_text()
    # Both monitors now use one symbolic T2, with no assumption of uniqueness.
    fence = once(
        fence, "(* anyconst *) reg [63:0] chosen_f;", "wire [63:0] chosen_f=tok;"
    )
    consume = once(consume, "assume (!seen);", "assert (!seen);")
    spec = consume + fence + (HERE / "late.svh").read_text()
    assert spec.count("assume (") == 1
    return unit, once(rtl, "endmodule", spec + "\nendmodule")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    unit, rtl = model(Path(sys.argv[1]))
    cache["run"](Path(sys.argv[2]), rtl, depth=5, unit=unit)
