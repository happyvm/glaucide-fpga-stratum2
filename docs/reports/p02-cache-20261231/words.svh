// SPDX-License-Identifier: Apache-2.0
// Check every register of the shifting header against the original snapshot.
// The transmit timestamp is frozen on transfer of its high word (offset 40).
wire [319:0] frozen_f = {m_ra,m_rb,m_rc};
wire [319:0] pending_f = {ra,rb,rc};
always @(posedge clk_net) begin
  if (is_meta) assert (pending_f == frozen_f);
  if (st==7) assert (signed_w && k==48);
  if (is_out) begin
    assert (k[1:0]==0 && k<length);
    if (k<=40) assert (pending_f == (frozen_f << {k,3'b000}));
    if (k==44) assert (ra[127:96]==m_t3[31:0]);
  end
  if (reply_valid && k<48) begin
    assert (reply_data[37:6] == expected_header);
    assert (reply_data[5:2] == 4'hf);
    assert (reply_data[1] == (!signed_w && k==44));
  end
end
