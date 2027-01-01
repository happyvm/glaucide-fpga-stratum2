#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the 80-SYNC-edge loss seen in the D1 trial at the reference servo."""

import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
generate = runpy.run_path(str(here.parents[1] / "publication/generate.py"))["generate"]
top = generate()
prefix, start, _ = top.partition("    select_offset(sgn ? -BAD : BAD);")
_, end, suffix = top.partition("  reg [2:0] old_state=0;")
if not (start and end):
    raise ValueError("publication stimulus changed")
Path(sys.argv[1]).write_text(
    prefix
    + """
    @(negedge sync);
    force `S.x8=1'b1;
    repeat (80) @(negedge sync);
    force `S.x8=1'b0;
    @(negedge sync);
    release `S.x8;
  end
"""
    + end
    + suffix
)
