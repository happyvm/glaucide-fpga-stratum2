#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Witness both threshold boundaries and a post-PANIC update on the tagged servo."""

import sys
from pathlib import Path

from focused import extract, once
from store import run

if __name__ == "__main__":
    top, work = map(Path, sys.argv[1:])
    unit, text = extract(top.read_text(), "sync_engine_servo")
    text = "`undef FORMAL\n" + once(
        text,
        "endmodule",
        """
    reg recovered_f=0;
    always @(posedge clk_sync) begin
      recovered_f <= !rst_sync && ev && st==5 && !big;
      if (!rst_sync) begin
        cover (ev && st==0 && th==64'd549755814 && !big);
        cover (ev && st==0 && th==64'd549755815 && big);
        cover (ev && st==0 && th==-64'd549755815 && big);
        cover (ev && st!=0 && th==(64'd1000<<32) && !huge);
        cover (ev && st!=0 && th==((64'd1000<<32)+1) && huge);
        cover (recovered_f && s_sync && !step_en);
        cover (synced);
      end
    end
endmodule""",
    )
    run(work, text, "cover", 20, unit=unit, covers=7)
