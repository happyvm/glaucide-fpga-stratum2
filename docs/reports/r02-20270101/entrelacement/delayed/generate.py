#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a testbench around the unchanged split top."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]


def generate():
    parent = (BASE / "s01-calendar-20270101/top.sv").read_text()
    parent, cut, _ = parent.partition("    for (integer n=0;n<2;n++)")
    assert cut
    for old, new in [
        (
            "always #20 tx=!tx;",
            """reg paused=0;
  wire quick=$test$plusargs("quick");
  always #20 if (tx || !paused) tx=!tx;""",
        ),
        ("feed[0:4095]", "feed[0:6143]"),
        ("words>4096", "words>2048"),
        ("feed,0,words-1", "feed,0,3*words-1"),
        ("  arty_top dut", "  wire tx_en; wire [3:0] txd;\n  arty_top dut"),
        (".mdio_i(1'b1)", ".mdio_i(1'b1),.tx_en(tx_en),.txd(txd)"),
    ]:
        assert parent.count(old) == 1
        parent = parent.replace(old, new)
    wire = (HERE / "pins.svh").read_text()
    return (
        parent
        + (HERE / "delayed.svh").read_text()
        + (HERE.parent / "tap.svh").read_text()
        + wire
    )


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(generate())
