#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Build a testbench around the complete Verilog, preserving the TX monitors."""

import runpy
import sys
from pathlib import Path

here = Path(__file__).resolve().parent
pub = runpy.run_path(str(here.parents[1] / "publication/generate.py"))["generate"]()
prefix, a, _ = pub.partition("    // No preloaded status")
_, b, suffix = pub.partition("  time edge_tx,")
if not a or not b:
    raise ValueError("publication wrapper changed")
Path(sys.argv[1]).write_text(prefix + (here / "inputs.svh").read_text() + b + suffix)
