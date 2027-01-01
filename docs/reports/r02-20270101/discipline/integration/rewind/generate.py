#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Wrap the complete Verilog and reuse the replay calendar and E1 pin monitor."""

import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
pub = runpy.run_path(str(here.parents[1] / "publication/generate.py"))["generate"]()
prefix, a, _ = pub.partition("    // No preloaded status")
_, b, suffix = pub.partition("  time edge_tx,")
replay = (here.parent / "replay/inputs.svh").read_text()
tasks = replay[
    replay.index("  task automatic seek") : replay.index(
        "  initial begin\n    wait(probe!=0);"
    )
]
old = "(sgn!=0 ? -64'h100000000 : 64'h100000000)"
clock = "always #20 tx=!tx;"
if not a or not b or clock not in prefix or old not in tasks:
    raise ValueError("publication or replay wrapper changed")
prefix = prefix.replace(clock, "reg paused=0;\n  always #20 if(tx || !paused) tx=!tx;")
tasks = tasks.replace(old, "-{rewind,32'd0}")
# A cancellation crossing back from SYS may interrupt an already visible SFD.
# Keep the inherited errors on any other short frame or non-idle muted pin.
marker = "    if (dut.mii_tx.muted) begin"
assert suffix.count(marker) == 1
suffix = suffix.replace(
    marker,
    marker
    + """
      if (nib!=0) begin
        $display("CUT %0d %0d %0d",sfd_pin,edge_tx,nib);
        last_end=edge_tx;
        nib=0;
      end""",
)
tap = (here.parents[2] / "entrelacement/tap.svh").read_text()
Path(sys.argv[1]).write_text(
    prefix + (here / "inputs.svh").read_text() + tasks + tap + b + suffix
)
