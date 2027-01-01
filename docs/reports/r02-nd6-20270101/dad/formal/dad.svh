// SPDX-License-Identifier: Apache-2.0
// France has no IPv6 upstream. Reconstruct the departure and the full
// post-SFD interval from transfers, without advancing the implementation.
reg [2:0] f_sync = 0;
reg [1:0] f_link = 0;
reg f_probe = 0, f_await = 0, f_counting = 0, f_valid = 0;
reg [2:0] f_words = 0;
reg [26:0] f_age = 0;
wire f_edge = f_sync[2] ^ f_sync[1];
wire f_begin = generating && req_valid && req_ready && req_data[159:32] == 0;
wire f_word = f_probe && out_valid && out_ready;
wire f_last = f_word && out_data[1];
wire f_expired = f_counting && f_age == 27'd67108863;
wire f_free = f_expired && st == 0 && !meta_valid;
wire f_hit = ck1 && good && (target == local_ll || target == local_gua)
    && (is_na ? (src != 0 && (dst[127:120] != 8'hff || !na_s)) :
        (src == 0 && dst == 128'hff0200000000000000000001ff500001 && !option_seen));
always @(posedge clk_net) begin
  f_valid <= 1;
  if (rst_net) begin
    f_sync <= 0;
    f_link <= 0;
    f_words <= 0;
    f_probe <= 0;
    f_await <= 0;
    f_counting <= 0;
    f_age <= 0;
  end else begin
    f_sync <= {f_sync[1:0],nd_sfd};
    f_link <= {f_link[0],phy_online};
    if (f_begin) f_probe <= 1;
    if (f_word) f_words <= f_words + 1;
    if (f_last) begin
      f_words <= 0;
      f_probe <= 0;
      f_await <= 1;
      f_age <= 0;
    end
    if (f_await && f_edge) begin
      f_await <= 0;
      f_counting <= 1;
    end
    if (f_counting && !f_expired) f_age <= f_age + 1;
    if (f_free) f_counting <= 0;
  end
  assert (f_link == {dad_link2,dad_link1});
  assert (f_sync == {sfd_seen,sfd2,sfd1});
  assert (f_edge == sfd_edge);
  assert (!waiting && !resolve_ready && !learn_valid && nd_result == 0);
  assert (dad_count == 0);
  assert (dad_tx == (rs0 || rs1 || solicitation));
  assert (!(dad_tx && dad_waiting));
  assert (!dad_tx || (rs0 || rs1 || ck2 || ck3 || generating || sending));
  assert (!(rs0 || rs1) || (target == local_ll || target == local_gua));
  assert (!rs1 || own);
  assert (!solicitation || dst == 0);
  assert (!solicitation || src == 128'hff0200000000000000000001ff500001);
  assert (f_probe == (sending && solicitation));
  assert (!(ck2 || ck3 || generating) || solicitation || target == local_ll || target == local_gua);
  assert (!f_begin || (dad_tx && req_data[31:0] == 32'h3a0018ff));
  assert (f_words == (f_probe ? output_word : 0));
  assert (f_words <= 5);
  assert (!f_word || (out_data[5:2] == 15 && !out_data[0] && (out_data[1] == (f_words == 5))));
  assert (!f_word || f_words != 0 || out_data[37:22] == 16'h8700);
  assert (f_last == dad_end);
  assert (f_await == in_flight);
  assert (!(f_await && f_counting));
  assert ((f_await || f_counting) == dad_waiting);
  assert (f_age == timeout && f_age <= 67108863);
  assert (dad_due == f_expired && dad_finish == f_free);
  assert (!dad_assign || (f_free && f_link[1] && !dad_discard));
  assert (!dad_ll_conflict || !dad_ll_ready);
  assert (!dad_gua_conflict || !dad_gua_ready);
  assert (!dad_gua_ready || dad_ll_ready);
  assert (dad_status == (f_link[1] ? {dad_gua_ready,dad_ll_ready} : 0));
  assert (!ck1 || (good && own == (target == local_ll || target == local_gua)));
  assert (!ck1 || (unspecified == (src == 0) && non_multicast == (target[127:120] != 255)));
  assert (!ck1 || to_target == (dst == target));
  assert (!ck1 || target_group == (dst == target || dst == target_group_w));
  assert (!ns_reply || (target == local_ll ? dad_status[0] : dad_status[1]));
  assert (!ck1 || conflict == (f_link[1] && f_hit));
  if (f_valid && !$past(rst_net)) begin
    if (dad_ll_ready && !$past(dad_ll_ready))
      assert ($past(f_free && dad_assign && !dad_ll_conflict));
    if (dad_gua_ready && !$past(dad_gua_ready))
      assert ($past(f_free && dad_assign && dad_ll_ready && !dad_gua_conflict));
    if ($past(dad_ll_conflict || (f_hit && f_link[1] && target == local_ll && !dad_status[0])))
      assert (dad_ll_conflict && dad_status == 0);
    if ($past(dad_gua_conflict || (f_hit && f_link[1] && target == local_gua && !dad_status[1])))
      assert (dad_gua_conflict && !dad_status[1]);
    if ($past(!f_link[1])) assert (dad_status == 0);
    if ($past((dad_tx || dad_waiting) && !f_link[1] && !f_free))
      assert (dad_discard);
  end
end
endmodule
