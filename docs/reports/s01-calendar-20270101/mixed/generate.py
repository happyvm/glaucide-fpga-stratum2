#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Combine the continuous leap test with the existing MII and grant monitors."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent.parent


def generate():
    parent = (HERE.parent / "top.sv").read_text()

    def change(a, b):
        nonlocal parent
        assert parent.count(a) == 1
        parent = parent.replace(a, b)

    change("[0:4095]", "[0:699999]")
    change("words>4096", "words>700000")
    change(
        "always #20 tx=!tx;",
        """wire tx_en;
  wire [3:0] txd;
  integer pt;
  initial begin
    if (!$value$plusargs("pt=%d",pt)) $fatal(1);
    #(pt); forever #20 tx=!tx;
  end""",
    )
    change(".mdio_i(1'b1)", ".mdio_i(1'b1),.tx_en(tx_en),.txd(txd)")
    change(
        "rst=0;\n    @(negedge clk);",
        """rst=0;
    repeat (50) @(negedge rx);
    for(integer i=0;i<words;i++) begin symbol=feed[i]; @(negedge rx); end
    symbol=0;
    repeat (4000) @(posedge rx);
    if (pending || dut.core.tx_path.store.used || tx_en || dut.und) $fatal(1,"not drained");
    $display("TIMES %0d %0d %0d %0d %0d %0d %0d %0d",fast_edge,net_edge,boundary,command,applied,tag,opened,blocked);
    @CHECKS
  end
  initial begin
    @(negedge rst);
    @(negedge clk);""",
    )
    checks = parent[
        parent.index("    if (!fast_edge || !close_tick") : parent.index(
            '    $display("RESULT'
        )
    ]
    checks = checks.replace(
        "local_hold!=31 || blocked!=2 || free_req!=2 || emitted!=2 || valid!=2",
        "local_hold!=31 || blocked<2 || emitted!=valid+aborts || valid<3",
    )
    parent = (
        parent[: parent.index("    for (integer n=0;n<2;n++)")]
        + parent[parent.index("  end\n  initial begin #16000000;") :]
    )
    change("@CHECKS", checks + "    $finish;")
    change("#16000000;", "#25000000;")
    declarations = (BASE / "s01-top-20270101/top.sv").read_text()
    declarations = declarations[
        declarations.index("  wire [4:0] grants=") : declarations.index("  wire full=")
    ]
    offers = (
        (BASE / "s01-access-20270101/monitor.svh")
        .read_text()
        .split("  wire [4:0] winners=")[0]
    )
    extra = (HERE / "tap.svh").read_text()
    turn = (BASE / "s01-turn-20270101/monitor.svh").read_text()
    return parent.removesuffix("endmodule\n") + declarations + offers + extra + turn


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(generate())
