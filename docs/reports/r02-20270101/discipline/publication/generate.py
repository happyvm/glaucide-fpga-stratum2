#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Wrap the unmodified split top, with a stimulus applied to the selection bus."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[2]
E = HERE.parents[1] / "entrelacement"


def generate():
    parent = (BASE / "s01-calendar-20270101/top.sv").read_text()
    parent, cut, _ = parent.partition("    @(negedge clk);")
    assert cut
    for old, new in [
        ("feed[0:4095]", "feed[0:12287]"),
        ("words>4096", "words>2048"),
        ("feed,0,words-1", "feed,0,6*words-1"),
        ("  arty_top dut", "  wire tx_en; wire [3:0] txd;\n  arty_top dut"),
        (".mdio_i(1'b1)", ".mdio_i(1'b1),.tx_en(tx_en),.txd(txd)"),
    ]:
        assert parent.count(old) == 1
        parent = parent.replace(old, new)
    return (
        parent
        + (HERE / "publication.svh").read_text()
        + (E / "delayed/pins.svh").read_text()
    )


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(generate())
