// SPDX-License-Identifier: Apache-2.0
`ifdef FORMAL
  // The holdover latch only belongs to SPIK, even during an extended
  // outage in which the public sync indicator is masked by x8.
  always @(posedge clk) if (!rst)
    assert (!small_spike || st == 3'd2);
`endif
