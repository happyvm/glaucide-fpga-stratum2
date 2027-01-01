#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count FCS ends over two windows in the P02 joined NET cone."""

import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "p02-top-20261231"
run = runpy.run_path(str(BASE / "check.py"))["run"]
model = runpy.run_path(str(BASE / "route.py"))["route"]


def build(top):
    rtl = model(top.read_text())
    for name, bits in [("hold", 9), ("drain", 14), ("want", 1), ("take", 1)]:
        anchor = "output [6:0] tap_pending"
        if rtl.count(anchor) != 1:
            raise ValueError(anchor)
        rtl = rtl.replace(anchor, f"output [{bits - 1}:0] tap_{name}, " + anchor)
        rtl = rtl.replace(
            "assign tap_pending = pending;",
            f"assign tap_{name} = {name};\n  assign tap_pending = pending;",
        )
        rtl = rtl.replace(
            "wire [6:0] route_pending;",
            f"wire [{bits - 1}:0] route_{name};\nwire [6:0] route_pending;",
        )
        rtl = rtl.replace(
            ".tap_pending(route_pending)",
            f".tap_{name}(route_{name}), .tap_pending(route_pending)",
        )
        if rtl.count(f"route_{name}") != 2:
            raise ValueError(name)
    return (
        rtl.removesuffix("endmodule\n")
        + (HERE / "backlog.svh").read_text()
        + "endmodule\n"
    )


def main(compact, sfd, work):
    for name, top in [("compact", compact), ("sfd", sfd)]:
        rtl = build(top)
        run(work / name, rtl, "joined", depth=3, count=103)
    rtl = re.sub(r"^\s*cover \(.*?\);$", "", rtl, flags=re.MULTILINE)
    rtl = rtl.replace(
        "    observing <= again",
        """    cover (again && age==2 && finished && route_pending>1);
    cover (age==3 && route_take);
    observing <= again""",
    )
    run(work / "witness", rtl, "joined", task="cover", depth=16, count=2)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
