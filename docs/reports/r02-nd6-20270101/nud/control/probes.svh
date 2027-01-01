// SPDX-License-Identifier: Apache-2.0
// Observe the request and last accepted word. The return toggle, input
// traffic, cache offer, resolution and all stalls are free in this model.
reg [2:0] f_sync = 0;
reg f_unicast = 0, f_multicast = 0, f_owned = 0;
reg [26:0] f_gap = 0;
reg f_last_uni = 0, f_turn = 0;
reg [127:0] f_ip;
reg [47:0] f_mac;
wire f_edge = f_sync[2] ^ f_sync[1];
wire f_depart = f_edge && (f_unicast || f_multicast);
wire f_offer = nud_valid && (!resolve_valid || f_turn);
wire f_free = first && !waiting && !f_unicast && !f_multicast;
wire f_accept = f_free && f_offer && !f_gap;
wire f_last = sending && solicitation && out_valid && out_ready && out_data[1];
wire f_local = target == local_ll || (gua_valid && target == local_gua);
wire f_data = generating || ck2 || ck3 || sending;
always @(posedge clk_net) begin
  if (rst_net) begin
    f_sync <= 0;
    f_unicast <= 0;
    f_multicast <= 0;
    f_owned <= 0;
    f_gap <= 0;
    f_last_uni <= 0;
    f_turn <= 0;
  end else begin
    f_sync <= {f_sync[1:0],nd_sfd};
    if (f_accept) begin
      f_ip <= nud_ip;
      f_mac <= nud_mac;
      f_owned <= 1;
      f_turn <= 0;
    end
    if (resolve_ready) f_turn <= 1;
    if (f_owned && (f_last || (rs1 && f_local))) f_owned <= 0;
    if (f_last) begin
      f_unicast <= f_owned;
      f_multicast <= !f_owned;
    end
    if (f_depart) begin
      f_unicast <= 0;
      f_multicast <= 0;
      f_last_uni <= f_unicast;
      f_gap <= 27'd67108863;
    end else if (f_gap) f_gap <= f_gap - 1;
  end

  assert (!dad_tx && !dad_waiting);
  assert ({sfd_seen,sfd2,sfd1} == f_sync);
  assert (f_turn == nud_turn);
  assert (f_accept == nud_start);
  assert (resolve_ready == (f_free && resolve_valid && !f_offer && !(f_gap && f_last_uni)));
  assert (nud_status == {first,f_unicast && f_edge,f_accept});
  assert (f_gap == nud_guard && f_last_uni == nud_last);
  assert (f_owned == nud_tx);
  assert (f_unicast == nud_flight);
  assert (f_multicast == in_flight && nd_flight == f_multicast);
  assert (!(f_unicast && f_multicast));
  assert (!(f_accept && (resolve_ready || retry)));
  assert (!f_last || (output_word == 7 && (f_owned ? nud_end : ns_end)));
  assert (!nud_end || (f_owned && f_last));
  assert (!ns_end || (!f_owned && f_last));
  assert (!f_gap || !(f_accept || f_owned || f_unicast));
  if (f_gap && f_last_uni) begin
    assert (!f_multicast && !waiting && !rs0 && !rs1 && !solicitation);
    assert (!resolve_ready && !retry);
  end
  if (f_unicast || f_multicast) begin
    assert (!resolve_ready && !f_accept && !f_last && !retry);
    assert (!rs0 && !rs1 && !solicitation);
  end
  if (f_unicast) assert (!waiting && !nd_result);
  if (waiting) assert (!(rs0 || rs1 || solicitation));
  if (rs1) assert (own == f_local);
  if (solicitation) assert (f_data);
  if (f_owned) begin
    assert (!waiting && !f_unicast && !f_multicast && !nd_result);
    assert ((rs0 || rs1) || (f_data && solicitation));
    assert (esrc == f_mac);
    if (!sending || output_word <= 2) assert (target == f_ip);
    if (solicitation) assert (src == f_ip);
    if (generating) begin
      assert (req_valid == req_ready);
      assert (req_data[335:160] == {f_mac,f_ip});
      assert (req_data[31:0] == {8'd58,16'd32,8'd255});
    end
    if (sending) begin
      assert (out_valid == out_ready);
      if (out_valid) begin
        assert (out_data[5:2] == 15 && !out_data[0]);
        assert (out_data[1] == (output_word == 7));
        if (output_word == 0) assert (out_data[37:22] == 16'h8700);
        if (output_word == 1) assert (out_data[37:6] == 0);
        if (output_word == 6) assert (out_data[37:22] == 16'h0101);
      end
      if (output_word == 3) assert (target == (f_ip << 32));
      if (output_word == 4) assert (target == (f_ip << 64));
      if (output_word == 5) assert (target == (f_ip << 96));
      if (out_valid && output_word >= 2 && output_word <= 5)
        assert (out_data[37:6] == target[127:96]);
    end
  end
end
endmodule
