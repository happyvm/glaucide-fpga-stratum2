// SPDX-License-Identifier: Apache-2.0
`ifdef FORMAL
  // Capture on cmb_go, then preserve through the divider and every
  // multiply microstep, including the one consuming the sign.
  always @(posedge clk) if (!rst && (s_divw || s_cmbm))
    assert (cmb_neg == dneg);
  // DIST updates one row at a time. Rows before ia must already satisfy
  // the property needed on exit. The fourth row is written on exit.
  always @(posedge clk) if (!rst && s_dist) begin
    assert ((next_pending & ~pending_refs) == 0);
    if (ia > 0 && el0) assert (ok0 && !pending_refs[0] && rd0 < 33'h180000000);
    if (ia > 1 && el1) assert (ok1 && !pending_refs[1] && rd1 < 33'h180000000);
    if (ia > 2 && el2) assert (ok2 && !pending_refs[2] && rd2 < 33'h180000000);
  end
  // Exhaustion clears the startup and previous-peer latches. When the
  // last decision stage reads the registered votes neither can pass.
  always @(posedge clk) if (!rst && epoch[15]) begin
    assert (!ever && !prev_v);
    if (s_fin1) assert (!g0 && !g1);
  end
`endif
`ifdef FORMAL_STATIC_PEER_IDS
  // ClientSync binds peer_ids to compile-time constants. Keep all 128
  // bits symbolic but fixed for this profile. No restriction on events.
  (* anyconst *) reg [127:0] configured_peer_ids;
  (* anyconst *) reg [2:0] configured_count;
  always @* assume (peer_ids == configured_peer_ids);
  always @* assume (n_en == configured_count);
`endif
