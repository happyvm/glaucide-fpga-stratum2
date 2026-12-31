#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Experimental admission based on work not yet reported at the FCS."""
from pathlib import Path
import sys
from backlog import replace_one

# This model is for simulation only. It assumes every observed acceptance
# reaches FcsAppend32 exactly once. It deliberately has no timeout.
TRIAL = """
  reg [7:0] pending = 0;
  wire [3:0] other = {3'b0, CORE.uarb4.t1} + {3'b0, CORE.uarb6.t1}
                   + {3'b0, CORE.arb4.t0} + {3'b0, CORE.arb6.t0}
                   + {3'b0, CORE.tx_arb.t0};
  wire retire_fcs = CORE.ef_tx_valid && CORE.ef_tx_ready && CORE.ef_tx_data[1];
  wire [8:0] following = {1'b0, pending} + other + take - retire_fcs;
  always @(posedge clk_net) begin
    if (rst_net) pending <= 0;
    else begin
      if (following[8] !== 1'b0) $fatal(1, "pending out of range");
      pending <= following[7:0];
    end
  end
  final if (pending !== 0) $fatal(1, "undrained work");
"""
if __name__ == '__main__':
    source, dest = map(Path, sys.argv[1:])
    needle = '  assign take = ((is_idle & meta_valid) & room)'
    gate = ' & (pending == 0) & (other == 0)'
    model = replace_one(source.read_text(), needle, TRIAL.replace('CORE.', 'arty_channels_tb.dut.core.') + needle + gate)
    dest.write_text(model)
