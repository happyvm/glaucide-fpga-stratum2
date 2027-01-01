// SPDX-License-Identifier: Apache-2.0
// Added to fence.svh. The watched token covers any peer, either way.
// No uniqueness assumption for response pairs. Non-time KoD is separate.
wire e2_open = is_meta || is_out || st == 3'd7;
wire e2_live = saved_f && !barred_f;
wire [63:0] e2_delta = distinct_t3 - m_rxts;
always @(posedge clk_net) begin
  if (done && go_n && xl_have_floor && !monotonic)
    assert(!consume && arm);
  if (e2_open && !kod) begin
    assert (m_rc == m_rxts);
    assert (!e2_live || monotonic);
    assert (!e2_live || m_rxts != chosen_f);
    if (send_o && at40) begin
      if (!xl_used) begin
        assert (t3 == distinct_t3);
        assert (!e2_delta[63] && e2_delta != 0);
        // Even when the predictor wraps, only a half-era distance
        // from the active receive timestamp could invalidate the order.
        if (e2_live && !rank_rx[63]) assert (t3 != chosen_f);
      end else assert (t3 == xl_t3);
    end
  end
  if (save_ctx) assert (!saved_f || m_rxts != chosen_f);
  if (barred_f && done && xl_lookup == chosen_f)
    assert(!xl_reply && origin == org);
end
