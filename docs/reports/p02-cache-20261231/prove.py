#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check interleaved context comparisons on the generated server."""

import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "p02-catalog-20261231"))
from focused import extract, once
from store import run


def server(source, labels):
    unit, rtl = extract(source, "server")
    # No key tables in proof artifacts. The caller interface can accept
    # either outcome at the end of verification. Keep the actual sequencer.
    rtl, n = re.subn(
        r"^  initial begin\n.*?^  end$", "", rtl, flags=re.MULTILINE | re.DOTALL
    )
    if n != 2:
        raise ValueError("review initialization")
    rtl, n = re.subn(r"^  initial for .*;$", "", rtl, flags=re.MULTILINE)
    if n != 10:
        raise ValueError("review array count")
    rtl = once(rtl, "(aes_state == wire_tag)", "f_accept")
    rtl = once(rtl, "(key_read != 128'h0)", "f_enabled")
    rtl = once(rtl, "rlq <= word_rd;", "rlq <= f_count;")
    rtl = once(
        rtl,
        "  input rst_net,",
        "  input rst_net, input f_enabled, input f_accept, input [47:0] f_count,",
    )
    for line in rtl.splitlines():
        if (
            "assert (" in line and line.split("// ")[-1] not in labels
        ) or "cover (" in line:
            rtl = once(rtl, line, "")
    if rtl.count("assert (") != len(labels):
        raise ValueError("review server assertions")
    return unit, rtl


MATCH = "xleave registered comparisons match both live ways at decision"
WORDS = "NTP reply header words match the captured reply image and transmit timestamp"
DATES = (
    "interleaved-capable server emits distinct nonzero receive and transmit timestamps"
)


def monitor(rtl, name):
    return once(rtl, "endmodule", (HERE / (name + ".svh")).read_text() + "\nendmodule")


def main(top, work):
    source = top.read_text()
    for name, label, depth in [
        ("words", WORDS, 3),
        ("dates", DATES, 3),
        ("match", MATCH, 4),
        ("ways", MATCH, 4),
    ]:
        unit, rtl = server(source, {label})
        if name != "match":
            rtl = monitor(rtl, name)
        run(work / name, rtl, depth=depth, unit=unit)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
