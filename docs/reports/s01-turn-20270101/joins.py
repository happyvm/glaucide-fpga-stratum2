#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Recheck credit conservation and require all IP ports free at zero debt."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "p02-top-20261231"


def main(z, f, root):
    joined = runpy.run_path(str(BASE / "route.py"))["route"]
    run = runpy.run_path(str(BASE / "check.py"))["run"]
    model = joined(z.read_text())
    assert model == joined(f.read_text())
    run(root / "joined", model, "joined", count=94)
    src = runpy.run_path(str(HERE.parent / "s01-source-20270101/prove.py"))
    for family in ("4", "6"):
        block = src["lane"](z, family)
        assert block == src["lane"](f, family)
        props = (
            (HERE.parent / "s01-access-20270101/empty.svh")
            .read_text()
            .split("    cover")[0]
        )
        props = props.replace("4", family)
        props += "end\nendmodule\n"
        src["run"](
            root / f"empty{family}",
            block.rsplit("endmodule", 1)[0] + props,
            unit="drain",
            depth=5,
        )
        print("empty", family, "PASS")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
