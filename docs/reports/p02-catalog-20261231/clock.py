#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the exact accumulator, including a natural era crossing after a step."""

import sys
from pathlib import Path

from focused import extract
from store import run

if __name__ == "__main__":
    top, work = map(Path, sys.argv[1:])
    unit, text = extract(top.read_text(), "clock")
    run(work / "prove", text, depth=3, unit=unit)
    run(work / "cover", text, "cover", 10, unit=unit, covers=2)
