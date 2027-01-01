// SPDX-License-Identifier: Apache-2.0
// Require normal command shapes for witnesses only. No assumption in proof.
reg f_prefix = 1;
wire f_legal = !learn_valid || f_initial || (f_update && (!f_ns ||
    (f_option && f_stale && !f_router && !f_override)));
wire f_refresh = learn_valid && f_update && f_match[0] && f_live0;
wire f_na = f_refresh && !f_ns;
wire f_peer = f_lookup && f_hit[0];
always @(posedge clk_net) begin
  f_prefix <= f_prefix && f_legal && !rst_net;
  if (f_prefix && f_legal && !rst_net && f_valid) begin
    cover (flush && f_peer && f_na && f_changed0 && f_override);
    if (!flush) begin
      cover (f_na && f_changed0 && f_override && f_stale && f_peer);
      cover (f_na && f_changed0 && f_override && !f_stale && stale0);
      cover (f_na && f_changed0 && !f_override && !stale0 && router0 && !f_router);
      cover (f_na && f_changed0 && !f_override && stale0 && nud_active[0]);
      cover (f_na && !f_option && !f_stale && stale0 && nud_active[0]);
      cover (f_na && f_option && !f_changed0 && !f_stale && stale0);
      cover (f_na && !f_option && f_stale && router0 && !f_router && f_peer);
      cover (f_na && f_option && !f_changed0 && f_stale && router0 && !f_router);
      cover (f_refresh && f_ns && f_changed0 && router0 && !f_router && f_peer);
      cover (f_refresh && f_ns && !f_changed0 && router0 && !f_router && !stale0);
      cover (f_existing0 && f_initial && f_changed0 && !f_override);
      cover (lookup_valid && !rsp_ready && stale0 && f_hit[0] && !learn_valid);
      cover (learn_valid && f_update && !(|f_match) && v0 && v1 && v2 && v3);
      cover (f_replace && rr == 0 && v0 && v1 && v2 && v3);
      cover (f_lookup && f_hit[3] && f_existing3 && f_update && f_changed3 && f_override);
    end
  end
end
