// SPDX-License-Identifier: Apache-2.0
// Independent decoding at CK1. The validated transport and checksum
// prerequisites are exercised on the simulated pins.
wire f_na = ck1 && good && is_na && src != 0 && src == target
          && target[127:120] != 8'hff && !option_bad && f_dst;
wire f_ns_refresh = ck1 && good && !is_na && src != 0 && f_local && option_seen
          && !option_bad && target[127:120] != 8'hff
          && (dst == target || dst == {104'hff0200000000000000000001ff,target[23:0]});
wire f_update = (f_na && !f_offer) || f_ns_refresh;
wire f_insert = learn_valid && !learn_data[3];
always @(posedge clk_net) begin
  assert (!dad_tx && !dad_waiting);
  assert (!nud_tx && !nud_flight && !nud_last);
  assert (learn_valid == (learn_ready && (f_offer || f_update)));
  assert ((learn_valid && learn_data[3]) == (learn_ready && f_update));
  assert (!(learn_valid && learn_data[3]) || (nd_result == 0 && !resolve_ready));
  assert (!learn_valid || learn_data[181:54] == (is_na ? target : src));
  assert (!learn_valid || learn_data[53:6] == mac);
  assert (!learn_valid || learn_data[5:4] == {(!is_na || !na_s),(is_na && na_router)});
  assert (!learn_valid || learn_data[2:0] == {!is_na,(is_na && na_override),option_seen});
  assert (!f_ns_refresh || ns_reply == learn_ready);
  assert (!f_update || learn_ready || (!ns_reply && !ndp_done));
  if (ck1) begin
    assert (unspecified == (src == 0));
    assert (own == f_local);
    assert (target_group == (dst == target || dst == target_group_w));
  end
  if (f_valid && !$past(rst_net)) begin
    if ($past(f_update && !learn_ready)) assert (ck1 && f_update);
    if ($past(f_update && learn_ready)) assert (!ck1);
    if ($past(take && ndp && pos == 4)) assert (na_override == $past(payload_data[35]));
  end
end
