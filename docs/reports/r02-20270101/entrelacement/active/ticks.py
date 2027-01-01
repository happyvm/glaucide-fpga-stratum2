#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the actual TX sampler cannot run ahead of active edges."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / "store-20261231"))
from store import once, run

UNIT = "arty_top_core_lat"


def model(top):
    source = top.read_text()
    if source.count(".tx_period(tx_period)") != 2:
        raise ValueError("observer wiring changed")
    (model,) = re.findall(
        r"^module " + UNIT + r"\(.*?(?=^endmodule$)", source, re.MULTILINE | re.DOTALL
    )
    model = once(model, "  input clk_tx,", "  input step, input do_tx, input do_net,")
    model = once(model, "  input clk_net,", "")
    for domain in ("tx", "net"):
        model = once(
            model,
            f"always @(posedge clk_{domain}) begin",
            f"always @(posedge step) if (do_{domain}) begin",
        )
    return "`undef FORMAL\n" + model + (HERE / "ticks.svh").read_text()


def main(compact, sfd, work):
    rtl = model(compact)
    if rtl != model(sfd):
        raise ValueError("different samplers")
    run(work / "ticks", rtl, depth=2, unit=UNIT)
    run(work / "activity", rtl, "cover", 12, covers=3, unit=UNIT)
    run(
        work / "overcount",
        once(
            rtl,
            "(stable ^ prior);\n  assign wire_w",
            "(stable | prior);\n  assign wire_w",
        ),
        "bmc",
        12,
        True,
        unit=UNIT,
    )
    run(
        work / "advance",
        once(rtl, "if (tick) begin", "if (1) begin"),
        "bmc",
        12,
        True,
        unit=UNIT,
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
