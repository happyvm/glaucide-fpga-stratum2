#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check queue sizes, then serialize all events that can delay a PollMiss."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parents[3] / "rtl/src"


def cycles(unit):
    text = (SRC / f"{unit}.rs").read_text()
    (value,) = re.findall(r"pub const MAX_EVENT_CYCLES: u64 = (\d+);", text)
    return int(value)


def check(top):
    rtl = top.read_text()

    def module(name):
        (unit,) = re.findall(
            r"^module arty_top_" + name + r"\b.*?(?=^endmodule$)",
            rtl,
            re.MULTILINE | re.DOTALL,
        )
        return unit

    links = {
        ("event", 380): ["smp", "a"],
        ("event", 19): ["miss", "c"],
        ("selected", 509): ["sel", "sv", "ss"],
        ("", 453): ["st"],
    }
    for (kind, width), names in links.items():
        name = "txhdl_chan" + ("_" + kind if kind else "")
        for node in names:
            assert f"arty_top_{name} #(.W({width})) {node}_chan(" in rtl
        queue = module(name)
        assert "head_v" in queue and ("tail_v" in queue) == (not kind)
    for path in ("samples", "misses"):
        block = module("core_sync_" + path)
        for reg in (
            "req1 <= request;",
            "req2 <= req1;",
            "ack1 <= ack;",
            "ack2 <= ack1;",
            "assign out_data = inp_data;",
            "assign accept = ((req2 != ack) & out_ready);",
        ):
            assert reg in block
    assert "assign go = ((inp_valid & a_ready) & b_ready);" in module(
        "core_sync_engine_fork"
    )
    assert "assign pop = (is_idle & sel_valid);" in module("core_sync_engine_servo")
    assert "assign sel_ready = (sel_valid & sel_valid);" in module(
        "core_sync_engine_state"
    )
    assert "assign drain_m = ((s_idle & (~samples_valid)) & miss_valid);" in module(
        "core_sync_engine_filter"
    )
    return sum(len(names) * (1 if kind else 2) for (kind, _), names in links.items())


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("enable assertions")
    a, b = map(check, map(Path, sys.argv[1:]))
    assert a == b == 9
    # Charge each queue position and each active processor, as well as
    # the waiting message itself, the full path in series.
    cells = a + 4 + 1
    per = cycles("clock_filter") + cycles("selection") + 61 + 64
    bound_ns = cells * per * 40
    print(
        "PollMiss path",
        a,
        "queue positions",
        cells,
        "events",
        per,
        "SYNC cycles each",
        bound_ns,
        "ns",
    )
    assert bound_ns < 2_000_000
