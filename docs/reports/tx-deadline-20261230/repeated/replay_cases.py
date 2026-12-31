# SPDX-License-Identifier: Apache-2.0
"""Extend the nine v7 pause patterns with the prior ARP and carry controls."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1] / 'tx-admission-20261230'
sys.path.insert(0, str(OLD/'repeated'))
import repeated

EXTRA = {
    'arp15': ([3], list(range(1, 60, 4)), 10),
    'arp8': ([3], list(range(1, 64, 8)), 20),
    'last_only': ([4], [1, 5, 9], 10),
    'separate': ([1, 4], [1, 5, 9], 10),
}
repeated.CASES.update(EXTRA)
repeated.CLOCK = repeated.replace_one(repeated.CLOCK, 'reg [31:0] targets, steps;',
                                      'reg [31:0] targets; reg [63:0] steps;')
repeated.CLOCK = repeated.replace_one(repeated.CLOCK, 'pos < 32', 'pos < 64')

# Capture the raw TX clock and the SYS sampling decisions passively.
DEADLINE = """
  always @(posedge `TBX.tx) if (!`TBX.rst) $display("X02 EDGE %0d", $time);
  always @(posedge `TBX.clk) if (!`TBX.rst) begin
    if (`FX.wr && `FX.word_pos == 0) $display("X02 OPEN %0d %h", $time, `FX.anchor);
    if (`FX.sfd_e) $display("X02 DELTA %0d %h %h %h %h %h", $time,
      `FX.lag_head, `FX.drift, `FX.late, `FX.pending, `FX.reject_w);
  end
"""


def build_v8(top, folder, phase):
    original = repeated.OBSERVER
    try:
        repeated.OBSERVER += DEADLINE
        repeated.build(top, folder, phase)
    finally:
        repeated.OBSERVER = original


if __name__ == '__main__':
    repeated.main()
