#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inductive poll service check on the generated UDP path."""

import contextlib
import io
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
src = runpy.run_path(str(HERE.parent / "s01-source-20270101/prove.py"))
path = HERE.parent / "p02-length-20261231"
sys.path.insert(0, str(path))
parent = runpy.run_path(str(path / "check.py"))


def once(s, old, new):
    assert s.count(old) == 1, old
    return s.replace(old, new)


def check(top, work):
    rtl = parent["build"](top.read_text())
    for old, new in [
        ("output [7:0] tap_delay", "output [7:0] tap_budget, output [7:0] tap_delay"),
        (
            "assign tap_delay = delay;",
            "assign tap_budget = poll_wait; assign tap_delay = delay;",
        ),
        ("wire [7:0] route_delay;", "wire [7:0] wait_budget; wire [7:0] route_delay;"),
        (".tap_delay(route_delay)", ".tap_budget(wait_budget),.tap_delay(route_delay)"),
    ]:
        rtl = once(rtl, old, new)
    checks = (HERE / "poll.svh").read_text()
    names = re.findall("wire (ok_poll_\\w+) =", checks)
    assert len(names) == 12
    tag = "assign invariant = &{"
    rtl = once(rtl, tag, checks + tag + ",".join(names) + ",")
    with contextlib.redirect_stdout(io.StringIO()):
        parent["prove"](work, rtl)
    print(work.name, "base and induction PASS", len(names), "poll predicates + 109 P02")


def empty(top, work):
    model = src["lane"](top, "4")
    i = model.rindex("endmodule")
    model = model[:i] + (HERE / "empty.svh").read_text() + "endmodule\n"
    for mode in ("prove", "cover"):
        src["run"](
            work / mode,
            model,
            depth=5 if mode == "prove" else 24,
            unit="drain",
            task=mode,
            covers=4 if mode == "cover" else None,
        )
    print("empty", work.name, "PASS")


if __name__ == "__main__":
    top = Path(sys.argv[1])
    work = Path(sys.argv[2])
    empty(top, work / "drain")
    check(top, work / "poll")
