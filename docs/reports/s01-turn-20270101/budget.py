#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Account for idle NET cycles coinciding with deferred grants at zero debt."""

import contextlib
import io
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def modules(p):
    return dict(
        re.findall(
            r"^module (\w+)\b(.*?^endmodule)", p.read_text(), re.MULTILINE | re.DOTALL
        )
    )


def check(old, new):
    a, b = modules(old), modules(new)
    assert a.keys() == b.keys() and len(a) == 102
    changed = sorted(i for i in a if a[i] != b[i])
    assert changed == [
        "arty_top_core_arb4",
        "arty_top_core_arb6",
        "arty_top_core_tx_arb",
    ]
    print("changed modules", changed)


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:3]))
    check(*map(Path, sys.argv[3:5]))
    with contextlib.redirect_stdout(io.StringIO()):
        prior = runpy.run_path(str(HERE.parent / "s01-source-20270101/budget.py"))
    # Every grant late in the window consumes one of the three permits.
    # The control header had already been offered at NET offset zero.
    assert prior["early"] * 20 - 121600 - prior["tail"] == 35480
    fixed = prior["fixed"]
    margin = prior["slack"] - 3
    windows = fixed // margin + 1
    assert (fixed, margin, windows) == (111100, 762, 146)
    print(
        "fixed, residual margin, excluded windows, upper bound ns",
        fixed,
        margin,
        windows,
        windows * prior["prior"]["net"] * 20,
    )
