// SPDX-License-Identifier: Apache-2.0
// Check validated advertisements at CK1 against the pending resolution.
reg f_valid = 0;
wire f_group = dst == 128'hff020000000000000000000000000001;
wire f_dst = dst[127:120] != 8'hff || (f_group && !na_s);
wire f_offer = ck1 && good && is_na && waiting && target == resolving
             && src == target && target[127:120] != 8'hff
             && option_seen && !option_bad && f_dst;
always @(posedge clk_net) begin
  f_valid <= 1;
  if (meta_valid && meta_data[80]) assert (!echo_ok);
  if (ck1 && waiting && is_na && good && src == target && target == resolving
      && src[127:120] != 8'hff && option_seen && !option_bad && learn_ready)
    assert (learn_valid == f_dst);
  assert (learn_valid == (f_offer && learn_ready));
  if (ck1) begin
    assert (good && source_target == (src == target));
    assert (non_multicast == (target[127:120] != 8'hff));
    if (waiting) assert (solicited == (target == resolving));
  end
  if (waiting) assert (timeout < 67108864);
  if (learn_valid) begin
    assert (learn_data == {resolving,mac,!na_s,na_router});
    assert (waiting && src == resolving && is_na);
    assert (!na_s || dst[127:120] != 8'hff);
    assert (option_seen && !option_bad);
  end
  if (f_valid) begin
    if ($past(rst_net || learn_valid)) assert (!waiting);
    else if ($past(rs_go)) begin
      assert (waiting && timeout == 0 && resolving == $past(target));
    end else if ($past(waiting)) begin
      assert (waiting == ($past(timeout) != 67108863));
      assert (timeout == $past(timeout) + 1 && resolving == $past(resolving));
    end else assert (!waiting);
    if ($past(!rst_net && take && ndp && pos == 4))
      assert ({na_router,na_s} == $past(payload_data[37:36]));
  end
  if (!rst_net) begin
    cover (ck1 && good && is_na && waiting && na_s && f_group && !learn_valid);
    cover (learn_valid && na_s && !learn_data[1]);
    cover (learn_valid && !na_s && f_group && learn_data[1] && learn_data[0]);
    cover (learn_valid && !na_s && !f_group && learn_data[1]);
  end
end
endmodule
