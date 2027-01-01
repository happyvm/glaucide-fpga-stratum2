#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove bounds on committed words, tracking slots and CDC progress."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "p02-retire-20261231"
prior = runpy.run_path(str(BASE / "prove.py"))
once, run = prior["once"], prior["run"]


def model(top):
    rtl = prior["design"](top) + (BASE / "retire.svh").read_text()
    rtl = once(
        rtl,
        "(rank != 0 && rank <= length)",
        "(rank != 0 && length >= (rank - 1)*16 + 1)",
    )
    return once(rtl, "endmodule", (HERE / "space.svh").read_text())


STORE = HERE.parent / "store-20261231"
UNIT = "arty_top_core_word_tx_cross"


def crossing(top):
    (rtl,) = re.findall(
        r"^module " + UNIT + r"\(.*?(?=^endmodule$)",
        top.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    rtl = once(rtl, "  input clk,", "  input clk, input f_w, input f_r,")
    rtl = once(
        rtl, "always @(posedge clk) begin", "always @(posedge clk) if (f_r) begin"
    )
    rtl = once(
        rtl, "always @(posedge clk_net) begin", "always @(posedge clk) if (f_w) begin"
    )
    return once(
        rtl + (STORE / "cross.svh").read_text(),
        "endmodule",
        (HERE / "bridge.svh").read_text(),
    )


def main(compact, sfd, work):
    prior["compare"](compact, sfd)
    bridge = crossing(compact)
    if bridge != crossing(sfd):
        raise ValueError("different CDC")
    run(work / "bridge", bridge, depth=2, unit=UNIT)
    run(work / "paths", bridge, "cover", 24, covers=6, unit=UNIT)
    run(
        work / "early",
        once(bridge, "remaining > 3 || out_ready", "remaining >= 3 || out_ready"),
        "bmc",
        22,
        True,
        unit=UNIT,
    )
    rtl = model(compact)
    run(work / "space", rtl, depth=2)
    run(
        work / "short",
        once(rtl, "assume (suffix_len >= 15);", "assume (suffix_len >= 1);"),
        "bmc",
        5,
        True,
    )
    for name in ["bridge", "space"]:
        smt = (work / name / "test/model/design_smt2.smt2").read_text()
        print(name, "induction PASS, assertions", smt.count("; yosys-smt2-assert "))
    print("bridge covers 6/6, negative controls 2/2")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
