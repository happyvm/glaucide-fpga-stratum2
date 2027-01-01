// SPDX-License-Identifier: Apache-2.0
// Bank-independent oracle. Registers are read before any write on this edge.
reg f_valid = 0;
wire f_tick = age_div == 49999999;
wire [3:0] f_update, f_match;
wire f_lookup = lookup_valid && rsp_ready;
wire f_existing = |f_match;
always @(posedge clk_net) begin
  f_valid <= 1;
  assert (age_div < 50000000);
  if (f_valid)
    assert (age_div == ($past(rst_net || f_tick) ? 0 : $past(age_div) + 1));
  assert (age_tick == f_tick);
  assert (learn_ready == learn_valid);
  assert (lookup_ready == f_lookup && rsp_valid == f_lookup);
  assert (f_update == (!learn_valid ? 4'b0 : f_existing ? f_match : 4'b1 << rr));
  assert (lfound == (k0 || k1 || k2 || k3));
  if (f_valid)
    assert (rr == ($past(rst_net || flush) ? 2'b0 :
                  $past(rr + (learn_valid && !f_existing))));
  if (f_lookup && !lfound) assert (rsp_data == 0);
  assert (!(v0 && v1 && ip0 == ip1));
  assert (!(v0 && v2 && ip0 == ip2));
  assert (!(v0 && v3 && ip0 == ip3));
  assert (!(v1 && v2 && ip1 == ip2));
  assert (!(v1 && v3 && ip1 == ip3));
  assert (!(v2 && v3 && ip2 == ip3));
  if (f_valid && !$past(rst_net) && !rst_net) begin
    cover (f_lookup && rsp_data[48] && stale0 && lookup_data == ip0 && !flush && !learn_valid);
    cover (f_lookup && rsp_data[48] && !stale0 && age0 == 122 && lookup_data == ip0);
    cover (f_lookup && rsp_data[48] && stale0 && lookup_data == ip0 && w0 && !learn_data[1] && !flush);
    cover (lookup_valid && !rsp_ready && stale0 && k0 && !flush && !learn_valid);
    cover (f_lookup && rsp_data[48] && stale3 && lookup_data == ip3 && !flush && !learn_valid);
  end
end
// @BANKS@
endmodule
