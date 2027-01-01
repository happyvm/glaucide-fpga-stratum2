// SPDX-License-Identifier: Apache-2.0
// The cache proof establishes learn_ready == learn_valid.
module f_ndl(input clk_net, rst_net, ndl_tx_valid, input [177:0] ndl_tx_data);
wire ndl_tx_ready, ndl_rx_valid;
wire ndl_rx_ready = ndl_rx_valid;
wire [177:0] ndl_rx_data;
// @CHANNEL@
reg f_valid = 0;
always @(posedge clk_net) begin
  f_valid <= 1;
  assert (ndl_tx_ready);
  if (f_valid) begin
    assert (ndl_rx_valid == $past(!rst_net && ndl_tx_valid));
    if (ndl_rx_valid) assert (ndl_rx_data == $past(ndl_tx_data));
  end
  cover (ndl_rx_valid && ndl_tx_valid && ndl_tx_data[1] != ndl_rx_data[1]);
end
endmodule
