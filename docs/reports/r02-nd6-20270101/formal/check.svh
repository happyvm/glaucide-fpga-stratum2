// SPDX-License-Identifier: Apache-2.0
// Local NET monitor. Count generated ICMPv6 messages on the transfer bus
// from the type byte through the last payload word, independently of send_end.
localparam [31:0] F_LAST = @LAST@;
reg f_valid = 0;
reg [2:0] f_words = 0, f_tries = 0;
reg f_ns = 0, f_active = 0;
reg [127:0] f_addr = 0;
wire f_tx = sending && out_valid && out_ready;
wire f_final = f_tx && f_ns && out_data[1];
wire f_stall = sending && solicitation && output_word == 7 && !out_ready;
wire f_expire = waiting && timeout == F_LAST;
wire f_fail = first && f_expire && f_tries == 3;
wire f_retry = first && f_expire && f_tries < 3;
wire f_local = target == local_ll || (gua_valid && target == local_gua);
wire f_drop = rs1 && f_local;
wire f_new = first && !waiting && resolve_valid;
wire f_group = dst == 128'hff020000000000000000000000000001;
wire f_dst = dst[127:120] != 8'hff || (f_group && !na_s);
wire f_offer = ck1 && good && is_na && waiting && target == resolving
             && src == target && target[127:120] != 8'hff
             && option_seen && !option_bad && f_dst;

always @(posedge clk_net) begin
  f_valid <= 1;
  if (rst_net) begin
    f_words <= 0;
    f_ns <= 0;
    f_tries <= 0;
    f_active <= 0;
  end else begin
    if (resolve_valid && resolve_ready) begin
      f_active <= 1;
      f_addr <= resolve_data;
    end
    if (nd_result != 0) f_active <= 0;
    if (f_tx) begin
      f_words <= out_data[1] ? 0 : f_words + 1;
      if (f_words == 0) f_ns <= out_data[37:30] == 135;
      if (out_data[1]) f_ns <= 0;
    end
    if (learn_valid || f_fail) f_tries <= 0;
    else if (f_final) f_tries <= f_tries + 1;
  end

  assert (f_active == (waiting || rs0 || rs1 || solicitation));
  if (f_active) assert (!resolve_ready);
  else assert (nd_result == 0);
  if (rs0 || rs1) assert (target == f_addr);
  if (waiting || solicitation) assert (resolving == f_addr);
  assert (f_words == (sending ? output_word : 0));
  assert (f_ns == (sending && solicitation && output_word != 0));
  assert (f_final == (send_end && solicitation));
  assert (f_tries == {1'b0,attempts});
  if (sending) begin
    assert (out_valid == out_ready);
    if (out_valid) begin
      assert (out_data[5:2] == 15 && !out_data[0]);
      assert (out_data[1] == (f_words == 7));
      if (f_words == 0) assert (out_data[37:30] == (solicitation ? 135 : 136));
    end
  end
  if (solicitation) begin
    assert (!waiting && f_tries < 3);
    assert (ck2 || ck3 || generating || sending);
    if (generating) begin
      assert (req_valid == req_ready);
      assert (req_data[31:0] == {8'd58,16'd32,8'd255});
    end
    if (!sending || f_words <= 2) assert (target == resolving);
    if (sending && f_words == 3) assert (target == (resolving << 32));
    if (sending && f_words == 4) assert (target == (resolving << 64));
    if (sending && f_words == 5) assert (target == (resolving << 96));
    if (f_tx && f_words >= 2 && f_words <= 5)
      assert (out_data[37:6] == target[127:96]);
  end
  if (f_stall) begin
    assert (!out_valid && !send_end && !learn_valid);
    assert (!waiting && !resolve_ready);
  end

  // At CK1 the address predicates refer to the current pending target.
  if (meta_valid && meta_data[80]) assert (!echo_ok);
  assert (learn_valid == (f_offer && learn_ready));
  if (ck1) begin
    assert (good && source_target == (src == target));
    assert (non_multicast == (target[127:120] != 8'hff));
    if (waiting) assert (solicited == (target == resolving));
  end
  if (learn_valid) begin
    assert (learn_data == {resolving,mac,!na_s,na_router});
    assert (waiting && src == resolving && is_na);
    assert (!na_s || dst[127:120] != 8'hff);
    assert (option_seen && !option_bad);
  end

  if (waiting) assert (f_tries > 0 && timeout <= F_LAST);
  assert (nd_result == (learn_valid ? 1 : ((f_fail || f_drop) ? 2 : 0)));
  if (f_expire && learn_valid) assert (nd_result == 1);
  if (f_tries != 0) assert (!resolve_ready);
  if (f_valid) begin
    if ($past(rst_net || learn_valid || f_fail || f_drop)) begin
      assert (!waiting && attempts == 0 && timeout == 0);
    end else if ($past(f_final)) begin
      assert (waiting && timeout == 0);
      assert (attempts == $past(attempts) + 1);
      assert (resolving == $past(resolving));
    end else begin
      assert (attempts == $past(attempts));
      assert (waiting == $past(waiting && !f_retry));
      if ($past(waiting && !f_expire)) assert (timeout == $past(timeout) + 1);
      else assert (timeout == $past(timeout));
      if ($past(f_tries != 0)) assert (resolving == $past(resolving));
    end
    if ($past(!rst_net && f_stall)) begin
      assert (sending && solicitation && output_word == 7);
      assert (out_data[37:2] == $past(out_data[37:2]));
      assert (!waiting && timeout == $past(timeout));
    end
    if ($past(!rst_net && take && ndp && pos == 4))
      assert ({na_router,na_s} == $past(payload_data[37:36]));
  end
  // Local destinations are rejected before the first NS. The configuration
  // is wired to the static addresses of the generated top.
  if (f_tries != 0 || solicitation) begin
    assert (resolving != local_ll && (!gua_valid || resolving != local_gua));
  end
  if (f_tries != 0 && !waiting) begin
    assert (rs0 || rs1 || solicitation);
    assert (timeout == F_LAST && f_tries < 3);
    if (rs0 || rs1) assert (target == resolving);
  end
  if (rs0 || rs1) assert (!waiting && !solicitation);
  if (rs1) assert (own == f_local);
  if (f_drop) assert (f_tries == 0);
  assert (resolve_ready == f_new);
  if (first && waiting && !f_expire && meta_valid && payload_valid && ndp_ok)
    assert (meta_ready && payload_ready);
  if (f_expire && !first && !learn_valid) assert (nd_result == 0);
  assert (retry == f_retry);
  assert (exhausted == f_fail);
  if (f_expire && !first) assert (!retry && !exhausted);
  if (f_valid && !$past(rst_net)) begin
    assert (rs0 == $past(f_retry || f_new));
    assert (rs1 == $past(rs0));
    assert (solicitation == $past((rs1 && !f_local) || (solicitation && !f_final)));
    if ($past(f_retry || f_new)) begin
      assert (rs0 && !waiting);
      assert (target == $past(f_retry ? resolving : resolve_data));
    end
    if ($past(rs0)) assert (rs1 && target == $past(target));
    if ($past(rs1 && !f_local)) begin
      assert (ck2 && solicitation && resolving == $past(target));
    end
    if ($past(ck2 && solicitation)) assert (ck3 && solicitation);
    if ($past(ck3 && solicitation)) assert (generating && solicitation);
    if ($past(generating && solicitation)) begin
      assert (solicitation && ($past(req_ready) ? sending : generating));
    end
    if ($past(sending && solicitation && !f_final)) begin
      assert (sending && solicitation);
      assert (output_word == $past(output_word) + $past(out_ready));
    end
    if ($past(f_final)) assert (first && !solicitation);
  end
  // @COVERS@
end
endmodule
