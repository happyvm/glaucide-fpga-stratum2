// SPDX-License-Identifier: Apache-2.0
// The identity check ignores FIFO latency, independently of queue occupancy.
wire [417:0] h_tx_data = head_data;
wire [416:0] i6m_tx_data = im_data[487:71];
// @PACK@
wire [417:0] f_prefix = h_unpack(h_compact_tx_data,1'b1);
wire [416:0] f_meta = i6m_unpack(i6m_compact_tx_data,1'b1);
localparam [127:0] F_ALL = 128'hff020000000000000000000000000001;
localparam [127:0] F_LINK = @LINK@;
localparam [127:0] F_GLOBAL = @GLOBAL@;
localparam [127:0] F_SOLICITED = {104'hff0200000000000000000001ff,F_LINK[23:0]};
wire f_local = dst == F_LINK || dst == F_GLOBAL;
wire f_mcast = dst == F_SOLICITED || dst == F_ALL;
wire f_all = dst == F_ALL && em_data[192:145] == 48'h333300000001;
wire f_operating = ll == F_LINK && gua == F_GLOBAL && sn == F_LINK[23:0];
always @(posedge clk_net) begin
  assert (h_unpack(h_compact_tx_data,1'b0) == 0);
  assert ({f_prefix[417:162],f_prefix[33:0]} == {head_data[417:162],head_data[33:0]});
  if (f_local || f_mcast) assert (f_prefix[161:34] == dst);
  else assert (f_prefix[161:34] == 0);
  assert (all_nodes == f_all);
  if (f_all) begin
    assert (!to_u);
    assert (to_i == (valid && outer_proto == 58));
    if (im_valid) assert (im_data[151] && im_data[359:232] == F_ALL);
  end
  if (im_valid && f_operating) begin
    assert (f_local || f_mcast);
    assert (im_data[151] == f_mcast);
    assert (im_data[359:232] == dst);
    assert (f_meta == i6m_tx_data);
  end
  cover (f_operating && im_valid && f_all);
  cover (f_operating && im_valid && dst == F_SOLICITED);
  cover (f_operating && im_valid && dst == F_LINK);
  cover (f_operating && im_valid && dst == F_GLOBAL);
end
endmodule
