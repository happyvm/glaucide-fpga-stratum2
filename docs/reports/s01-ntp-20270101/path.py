#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bind a clean start to a finite UDP publication time, including signing."""

import contextlib
import io
import re
import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "s01-access-20270101"
poll = runpy.run_path(str(OLD / "prove.py"))
parent = poll["parent"]
once = poll["once"]


def build(top):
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
    checks = (OLD / "poll.svh").read_text() + (HERE / "poll.svh").read_text()
    for f in "46":
        checks += (
            (HERE / "reply.svh")
            .read_text()
            .replace("@F", f)
            .replace("@V", str(int(f == "6")))
        )
    names = re.findall(r"^wire (ok_\w+) =", checks, re.MULTILINE)
    assert len(set(names)) == len(names)
    tag = "assign invariant = &{"
    return once(rtl, tag, checks + tag + ",".join(names) + ","), len(names) + 109


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for name, top in (("compact", compact), ("sfd", sfd)):
        rtl, count = build(top)
        with contextlib.redirect_stdout(io.StringIO()):
            parent["prove"](work / name, rtl)
        print(name, count, "predicates PASS base and induction", flush=True)
        if name == "compact":
            for label, mutation in (
                (
                    "premature",
                    (
                        "since40<7 ? udp4_tx_st==since40",
                        "since40<6 ? udp4_tx_st==since40",
                    ),
                ),
                (
                    "past",
                    ("collect4<=2 && uy4_rx_ready", "collect4==0 && uy4_rx_ready"),
                ),
                ("late", ("tail6<3 || step6==tail6+1", "tail6<3 || step6==tail6+2")),
            ):
                with contextlib.redirect_stdout(io.StringIO()):
                    parent["prove"](work / label, rtl, mutation)
                print(label, "rejected by induction", flush=True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
