#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all 16 words of the NET to fast-clock crossing, in arbitrary clock order."""
from pathlib import Path
import re
import sys

from store import once, run

UNIT = 'arty_top_core_word_tx_cross'


def main(top, work):
    rtl, = re.findall(r'^module '+UNIT+r'\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    rtl = once(rtl, '  input clk,', '  input clk, input f_w, input f_r,')
    rtl = once(rtl, 'always @(posedge clk) begin', 'always @(posedge clk) if (f_r) begin')
    rtl = once(rtl, 'always @(posedge clk_net) begin', 'always @(posedge clk) if (f_w) begin')
    model = rtl+(Path(__file__).parent/'cross.svh').read_text()
    run(work/'prove', model, depth=2, unit=UNIT)
    run(work/'cover', model, 'cover', 90, covers=4, defines='-DWITNESSES', unit=UNIT)
    for name, old, new in [
        ('write', 'mem[wbin[3:0]] <=', "mem[wbin[3:0]^4'd1] <="),
        ('read', 'mem[rbin[3:0]]', "mem[rbin[3:0]^4'd1]"),
        ('publish', 'wgray_r2 <= wgray_r1;', 'wgray_r2 <= wgray;'),
        ('credit', 'rgray_w2 <= rgray_w1;', 'rgray_w2 <= rgray;'),
        ('stall', 'assign pop = ((~empty) & out_ready);', 'assign pop = ~empty;'),
    ]:
        run(work/name, once(model, old, new), 'bmc', 10, True, unit=UNIT)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
