// SPDX-License-Identifier: Apache-2.0
// Discharged by ways.svh at the arbitrary address equal to xl_lookup_slot.
always @(posedge clk_net) begin
  if (done && valid_w && old_hit) assume (xl_old_tx_q != 0);
  if (is_recv || verifying || st==6 || is_wait) assert (m_rxts != 0);
  if (is_meta || is_out || st==7) begin
    assert (m_rc != 0);
    if (kod) begin
      assert (!xl_used);
      assert (m_rc == {org[63:2],2'b10});
    end else begin
      assert (m_rc == m_rxts);
      if (xl_used) assert (xl_t3 != m_rc && xl_t3 != 0);
    end
    if (send_o && at40) begin
      assert (t3 != 0 && t3 != m_rc);
      assert (reply_data[37:6] == t3[63:32]);
    end
  end
end
