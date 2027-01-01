// SPDX-License-Identifier: Apache-2.0
// In this separate witness model only, the divider ticks on every edge.
reg f_prefix = 1;
wire f_legal = !learn_valid || f_initial || (f_update && (!f_ns ||
    (f_option && f_stale && !f_router && !f_override)));
wire f_attempt = f_match[0] && learn_valid && f_lookup && lookup_data == f_ip;
always @(posedge clk_net) begin
  f_prefix <= f_prefix && f_legal && !rst_net;
  if (f_valid && f_prefix && f_legal && !rst_net && !flush && f_attempt) begin
    cover (age0 == 127 && f_hit[0] && f_update && !f_ns && !f_option && f_stale);
    cover (age0 == 128 && !f_hit[0] && f_update && !f_ns && f_changed0 && f_override);
    cover (age0 == 128 && !f_hit[0] && f_update && f_ns && f_changed0);
    cover (age0 == 128 && !f_hit[0] && f_initial && f_changed0 && !f_override);
  end
end
