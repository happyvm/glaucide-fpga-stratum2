// SPDX-License-Identifier: Apache-2.0
// Independent cache contract. No DUT decision wires in the reference policy.
reg f_valid = 0;
wire [127:0] f_ip;
wire [47:0] f_mac;
wire f_stale, f_router, f_update, f_ns, f_override, f_option;
assign {f_ip,f_mac,f_stale,f_router,f_update,f_ns,f_override,f_option} = learn_data;
wire f_tick = age_div == 27'd49999999;
wire [3:0] f_match, f_hit;
wire f_lookup = lookup_valid && rsp_ready;
wire f_initial = !f_update && !f_ns && f_option;
wire f_replace = learn_valid && f_initial && !(|f_match);
// @BANKS@

always @(posedge clk_net) begin
  f_valid <= 1;
  assert (age_div < 50000000);
  if (f_valid) begin
    assert (age_div == ($past(rst_net || f_tick) ? 0 : $past(age_div) + 1));
    assert (rr == ($past(rst_net || flush) ? 2'b0 : $past(rr + f_replace)));
  end
  assert (learn_ready == learn_valid);
  assert (lookup_ready == f_lookup && rsp_valid == f_lookup);
  if (f_lookup && !(|f_hit)) assert (rsp_data == 0);
  assert (!(v0 && v1 && ip0 == ip1));
  assert (!(v0 && v2 && ip0 == ip2));
  assert (!(v0 && v3 && ip0 == ip3));
  assert (!(v1 && v2 && ip1 == ip2));
  assert (!(v1 && v3 && ip1 == ip3));
  assert (!(v2 && v3 && ip2 == ip3));
end
// @COVER@
endmodule
