// SPDX-License-Identifier: Apache-2.0
// Local induction over the cache boundary. Inputs are unconstrained.
reg f_valid = 0;
wire [127:0] f_ip;
wire [47:0] f_mac;
wire f_stale, f_router, f_update, f_ns, f_override, f_option;
assign {f_ip,f_mac,f_stale,f_router,f_update,f_ns,f_override,f_option} = learn_data;
wire f_tick = age_div == 27'd49999999;
wire [3:0] f_match, f_hit, f_due;
wire f_lookup = lookup_valid && rsp_ready;
wire f_initial = !f_update && !f_ns && f_option;
wire f_replace = learn_valid && f_initial && !(|f_match);
localparam [28:0] DELAY_LAST = 29'd249999999;
localparam [28:0] PROBE_LAST = 29'd67108863;

// Reference priority selector. Rotate the vector, isolate its least
// significant set bit and restore the original bank numbering.
wire [3:0] f_scan = {f_due,f_due} >> nud_rr;
wire [3:0] f_first = f_scan & (-f_scan);
wire [3:0] f_winner = {f_first,f_first} >> (3'd4 - nud_rr);
wire f_offer = |f_winner && !(|nud_pending) && !flush && !nud_status[0];
wire f_take = (|nud_offer) && nud_status[0];
wire [1:0] f_after = nud_offer[3] ? 0 : nud_offer[2] ? 3 : nud_offer[1] ? 2 : 1;
wire [5:0] f_lifetime = (reach_rng == 0 || reach_rng == 31) ? 30 : 15 + reach_rng;
wire [4:0] f_rng = !reach_rng ? 5'd1 : {reach_rng[3:0],reach_rng[4] ^ reach_rng[2]};
reg [3:0] f_waiting = 0;
// @BANKS@

always @(posedge clk_net) begin
  f_valid <= 1;
  f_waiting <= f_due;
  assert (age_div < 50000000);
  assert ($onehot0(nud_pending));
  assert ($onehot0(nud_offer));
  assert (!(|nud_offer) || !(|nud_pending));
  assert ($onehot0(nud_selected));
  assert (nud_valid == f_offer);
  if (f_valid) begin
    assert (age_div == ($past(rst_net || f_tick) ? 0 : $past(age_div) + 1));
    assert (reach_rng == ($past(rst_net) ? 0 : $past(f_rng)));
    assert (rr == ($past(rst_net || flush) ? 2'b0 : $past(rr + f_replace)));
    assert (nud_rr == ($past(rst_net || flush) ? 2'b0 : $past(f_take ? f_after : nud_rr)));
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
