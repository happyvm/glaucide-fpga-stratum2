#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the exact split configuration, preserving all internal FORMAL properties."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "store-20261231"))
from store import once, run

__all__ = ["HERE", "extract", "once"]


def extract(source, name):
    unit = "arty_top_core_" + name
    (rtl,) = re.findall(
        r"^module " + unit + r"\(.*?^endmodule$", source, re.MULTILINE | re.DOTALL
    )
    return unit, rtl


def discipline(source, work):
    for name, n in [("servo", 5), ("state", 5)]:
        unit, text = extract(source, "sync_engine_" + name)
        if name == "state":
            run(work / "state", text, depth=3, unit=unit)
        run(
            work / (name + "_cover"),
            text,
            "cover",
            72 if name == "servo" else 46,
            unit=unit,
            covers=n,
        )


if __name__ == "__main__":
    top, work = map(Path, sys.argv[1:])
    discipline(top.read_text(), work)
