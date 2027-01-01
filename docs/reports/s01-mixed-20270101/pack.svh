// SPDX-License-Identifier: Apache-2.0
// From the ingress byte channel to the FIFO write port with continuous space.
module drain(input clk_rx,rst_rx,input [9:0] b_tx_data,input b_tx_valid);
  wire rst=rst_rx;
  wire b_tx_ready;
  @CHANNELS@
  @PACK@
  reg [2:0] pipe=0;
  always @(posedge clk_rx) begin
    if (rst_rx) pipe<=0;
    else begin
      pipe<={pipe[1:0], b_tx_valid && b_tx_data[1]};
      assert (b_tx_ready && w_tx_ready);
      assert (b_rx_ready==b_rx_valid);
      assert (pipe[0]==(b_rx_valid && b_rx_data[1]));
      assert (pipe[1]==(w_tx_valid && w_tx_data[1]));
      assert (pipe[2]==(w_rx_valid && w_rx_data[1]));
      cover (pipe[2] && w_rx_data[5:2]==14);
    end
  end
endmodule
