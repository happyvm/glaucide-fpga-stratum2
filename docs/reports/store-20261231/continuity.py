#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Connect the memory induction to the assumption made by the MAC service proof."""
from pathlib import Path
import sys
from store import build, once, run


def main(top, work):
    design = build(top)
    original = 'assign can = ((have & read_valid) & (busy | free));'
    design = once(design, 'assign can = ((have & read_valid) & allow);', original)
    design = once(design, 'assign free = (((~busy) & (~unres)) & (ak2 == par_w));',
                  'assign free = allow;')
    design = once(design, 'have && allow && tx_frames_ready',
                  'have && (busy || allow) && tx_frames_ready')
    # The independent word proof establishes the cut at the published end.
    design = once(design, 'endmodule', """
reg f_open = 0;
always @(posedge clk) begin
    if (f_r && snd && rp1 == cpt) assume (tx_frames_data[1]);
    if (rst) f_open <= 0;
    else if (f_r && snd) f_open <= !tx_frames_data[1];
    assert (f_open == busy);
    if (f_open) assert (have && tx_frames_valid == tx_frames_ready);
    cover (f_r && f_open && !allow && tx_frames_valid && tx_frames_data[1]);
end
endmodule""")
    run(work/'continue', design, depth=2, defines='-DPOINTERS')
    run(work/'witness', design, 'cover', 16, covers=1, defines='-DPOINTERS')
    run(work/'stall', once(design, original, 'assign can = have && read_valid && free;'),
        'bmc', 14, True, defines='-DPOINTERS')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
