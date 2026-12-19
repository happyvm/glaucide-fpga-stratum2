// SPDX-License-Identifier: Apache-2.0
// One registered entry for backpressurable, low-rate events. Ready depends
// only on local storage, so the receiver cannot create a combinational loop.
module arty_top_txhdl_chan_event #(parameter W = 1)(
  input clk,
  input rst,
  input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg [W-1:0] head = 0;
  reg head_v = 0;
  assign tx_ready = !head_v;
  assign rx_data = head;
  assign rx_valid = head_v;
  always @(posedge clk) begin
    if (rst || (head_v && rx_ready)) begin
      head <= 0;
      head_v <= 0;
    end else if (!head_v && tx_valid) begin
      head <= tx_data;
      head_v <= 1;
    end
  end
endmodule
