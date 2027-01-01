#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound the age of backpressure and check the absence of gaps in MII trains."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MIXED = HERE.parent / "s01-mixed-20270101"
SPACE = HERE.parent / "s01-space-20270101"
base = runpy.run_path(str(SPACE / "prove.py"))
prior = runpy.run_path(str(MIXED / "prove.py"))
run, once = base["run"], base["once"]


def crossing(top):
    return once(base["crossing"](top), "endmodule", (HERE / "cross.svh").read_text())


def busy(top):
    rtl = (
        prior["model"](top).rsplit("endmodule", 1)[0]
        + (MIXED / "mixed.svh").read_text()
    )
    return rtl.rsplit("endmodule", 1)[0] + (HERE / "busy.svh").read_text()


tails = runpy.run_path(str(HERE.parent / "tx-admission-20261230/tails/run.py"))


def gaps(top):
    rtl = tails["build"](tails["blocks"](top.read_text()))
    return (
        once(rtl, "module tails(", "module drain(").rsplit("endmodule", 1)[0]
        + (HERE / "gaps.svh").read_text()
    )


def extract(top, unit, name):
    (data,) = re.findall(
        r"^module " + unit + r"\b.*?(?=^endmodule$)",
        top.read_text(),
        re.MULTILINE | re.DOTALL,
    )
    return "`undef FORMAL\n" + data + (HERE / (name + ".svh")).read_text()


def main(compact, sfd, work):
    for name, make, unit, depth in [
        ("gaps", gaps, "drain", 5),
        ("chan", None, "arty_top_txhdl_chan", 3),
        ("fcs", None, "arty_top_core_eth_tx_fcs", 3),
        ("cross", crossing, base["UNIT"], 10),
        ("busy", busy, "drain", 6),
    ]:

        def model(top, make=make, unit=unit, name=name):
            return make(top) if make else extract(top, unit, name)

        rtl = model(compact)
        if rtl != model(sfd):
            raise ValueError(name)
        run(work / name, rtl, depth=depth, unit=unit, defines="-DETHERNET")
        smt = (work / name / "test/model/design_smt2.smt2").read_text()
        assert (
            "successful proof by k-induction" in (work / name / "test/PASS").read_text()
        )
        print(name, "assertions", smt.count("; yosys-smt2-assert "))
        # Only the new covers. The other witnesses live in the parent campaigns.
        marker = rtl.rindex("// SPDX-License-Identifier:")
        witness = (
            re.sub(r"^\s*cover \(.*?;", "", rtl[:marker], flags=re.MULTILINE)
            + rtl[marker:]
        )
        if name == "cross":
            witness = once(
                witness,
                "reg [1:0] phase = 0;",
                """reg [1:0] phase = 0;
            always @(posedge clk) assume (!rst && inp_valid && !out_ready);""",
            )
        run(
            work / (name + "_cover"),
            witness,
            "cover",
            {"cross": 68, "fcs": 19, "busy": 34}.get(name, 9),
            covers=1 if name == "chan" else 2,
            unit=unit,
            defines="-DETHERNET",
        )
        controls = {
            "busy": ("warm!=3 || occupied", "warm!=2 || occupied"),
            "gaps": ("missing[2] || accepted[1]", "missing[2]"),
            "chan": ("tx_ready || previous_stall", "tx_ready"),
        }
        if name in controls:
            run(
                work / (name + "_bad"),
                once(rtl, *controls[name]),
                "bmc",
                34 if name == "busy" else 10,
                True,
                unit=unit,
                defines="-DETHERNET",
            )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
