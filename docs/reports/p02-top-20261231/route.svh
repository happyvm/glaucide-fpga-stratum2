// SPDX-License-Identifier: Apache-2.0
// Check conservation at each cut. The counters observe, never drive, the DUT.
@FAMILIES@
wire [7:0] live = 8'd0 + v4_count5 + v6_count5 + debt + (fcs_st != 0);
reg reset_seen = 0;
always @(posedge clk_net) begin
  reset_seen <= rst_net;
  if (reset_seen) assert (!route_pending && !live);
  assert (!h3_tx_valid && !h3_rx_valid && h3_tx_ready);
  assert (udp4_tx_st <= 6 && udp6_tx_st <= 6 && fcs_st <= 4);
  assert (route_pending == live);
  assert (live <= 27);
  assert (!finished || route_pending != 0);
  assert (!route_outstanding[7]);
  assert (route_outstanding <= 27);
end
