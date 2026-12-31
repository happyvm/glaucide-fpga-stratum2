#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound completion feedback with clocks and confirmation backpressure independent."""
from pathlib import Path
import re
import sys
from store import HERE, UNIT, once, run


def main(top, work):
    text, = re.findall(r'^module '+UNIT+r'\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    for old, new in [
        ('  input clk,', '  input clk, input f_w, input f_r, input head_ready, input terminal, input cancel,'),
        ('always @(posedge clk) begin', 'always @(posedge clk) if (f_w) begin'),
        ('always @(posedge clk_tx) begin', 'always @(posedge clk) if (f_r) begin'),
        ('(have & read_valid) & (busy | free)', 'head_ready & (busy | free)'),
        ('assign hlast = readq[0];', 'assign hlast = terminal;'),
        ('assign invalid = (cancel2 & unres);', 'assign invalid = (cancel & unres);'),
    ]:
        text = once(text, old, new)
    text = '`undef FORMAL\n'+text+(HERE/'feedback.svh').read_text()
    run(work/'prove', text, depth=2)
    run(work/'cover', text, 'cover', 32, covers=4)
    for name, old, new in [
        ('early', 'ak2 <= ak1;', 'ak2 <= ack;'),
        ('stalled', 'if (send) begin', 'if (send && !pend) begin'),
        ('hold', 'win <= (win + 4\'h1);', 'win <= win;'),
    ]:
        run(work/name, once(text, old, new), 'bmc', 28, True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
