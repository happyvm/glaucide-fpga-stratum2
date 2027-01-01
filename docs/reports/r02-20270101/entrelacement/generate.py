#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reuse the actual guard test's boot and leap, with a second full second of MII."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1]


def generate():
    parent = (BASE / "s01-calendar-20270101/top.sv").read_text()
    pin = (BASE / "s01-turn-20270101/monitor.svh").read_text()

    def change(a, b):
        nonlocal parent
        assert parent.count(a) == 1
        parent = parent.replace(a, b)

    change("  arty_top dut", "  wire tx_en; wire [3:0] txd;\n  arty_top dut")
    change(".mdio_i(1'b1)", ".mdio_i(1'b1),.tx_en(tx_en),.txd(txd)")
    change(
        "if (n==1) wait(opened!=0);",
        "if (n==1) repeat (25000000-words-1) @(negedge rx);",
    )
    change("#16000000;", "#1020000000;")
    change(
        "blocked!=2 || free_req!=2 || emitted!=2 || valid!=2",
        "blocked!=0 || free_req!=8 || emitted!=8 || valid!=8",
    )
    return (
        parent.removesuffix("endmodule\n")
        + (HERE / "tap.svh").read_text()
        + pin[pin.index("  reg active_rx=") :].replace("|retained || ", "")
    )


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(generate())
