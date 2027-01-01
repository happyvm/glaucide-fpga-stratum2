#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check descriptor occupancy, blocking and service of all three active lanes."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = runpy.run_path(str(HERE.parent / "s01-source-20270101/prove.py"))
turn = runpy.run_path(str(HERE.parent / "s01-turn-20270101/formal.py"))
run = src["run"]


def model(top, f):
    if f == "fcs":
        unit = "arty_top_core_eth_tx_fcs"
        block = turn["credits"]["extract"](top.read_text(), unit)
        return unit, "`undef FORMAL\n" + block.rsplit("endmodule", 1)[0] + (
            HERE / "terminal.svh"
        ).read_text()
    if f == "eth":
        unit = "arty_top_core_tx_arb"
        rtl = turn["credits"]["extract"](top.read_text(), unit)
        return unit, "`undef FORMAL\n" + rtl.rsplit("endmodule", 1)[0] + (
            HERE / "rotation.svh"
        ).read_text()
    rtl = src["lane"](top, f)
    extra = (
        (HERE / "lane.svh")
        .read_text()
        .replace("@F", f)
        .replace("@H", "1" if f == "4" else "2")
    )
    return "drain", rtl.rsplit("endmodule", 1)[0] + extra


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for top in (compact, sfd):
        turn["credits"]["verify_wiring"](top.read_text())
    for f in ("fcs", "eth", "4", "6"):
        unit, rtl = model(compact, f)
        assert (unit, rtl) == model(sfd, f)
        folder = work / f
        run(folder, rtl, depth=6, unit=unit)
        assert "successful proof by k-induction" in (folder / "test/PASS").read_text()
        print(
            f,
            (folder / "test/model/design_smt2.smt2")
            .read_text()
            .count("; yosys-smt2-assert "),
            "assertions",
            flush=True,
        )
        marker = rtl.rindex("// SPDX-License-Identifier:")
        bench = (
            re.sub(r"^\s*cover \(.*?;", "", rtl[:marker], flags=re.MULTILINE)
            + rtl[marker:]
        )
        if f == "6":
            bench = (
                bench.rsplit("endmodule", 1)[0]
                + (HERE.parent / "s01-source-20270101/witness.svh").read_text()
            )
        run(
            work / (f + "_cover"),
            bench,
            "cover",
            24,
            covers=3 if f == "eth" else 2,
            unit=unit,
        )
        old, new = (
            ("bypass<=2", "bypass<=1")
            if f == "eth"
            else (
                "assert (h@H_tx_valid);".replace("@H", "1" if f == "4" else "2"),
                "assert (1'b0);",
            )
        )
        if f == "fcs":
            old, new = "!finished || terminal || tail_pending", "!finished || terminal"
        run(
            work / (f + "_bad"),
            src["once"](bench, old, new),
            "bmc",
            24 if f == "fcs" else 12,
            True,
            unit=unit,
        )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
