#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Wrap a split top in the delayed fixture with a new stimulus process."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent / "delayed"


def generate():
    parent = runpy.run_path(str(PARENT / "generate.py"))["generate"]()
    old = (PARENT / "delayed.svh").read_text()
    for before, after in [
        (
            'reg paused=0;\n  wire quick=$test$plusargs("quick");\n  always #20 if (tx || !paused) tx=!tx;',
            "`define Q dut.core.tx_path.store",
        ),
        ("feed[0:6143]", "feed[0:10239]"),
        ("feed,0,3*words-1", "feed,0,5*words-1"),
        (old, (HERE / "bursts.svh").read_text()),
    ]:
        assert parent.count(before) == 1
        parent = parent.replace(before, after)
    return parent


if __name__ == "__main__":
    Path(sys.argv[1]).write_text(generate())
