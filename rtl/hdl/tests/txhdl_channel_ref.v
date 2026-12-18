// SPDX-License-Identifier: Apache-2.0
// Golden registered channel emitted by the pinned TxHDL version.
module arty_top_txhdl_chan #(parameter W = 1)(
  input clk,
  input rst,
  input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg [W-1:0] head = 0;
  reg [W-1:0] tail = 0;
  reg head_v = 0;
  reg tail_v = 0;
  wire push = tx_valid & ~tail_v;
  wire pop = rx_ready & head_v;
  wire hv1 = pop ? tail_v : head_v;
  wire [W-1:0] h1 = pop ? tail : head;
  wire tv1 = pop ? 1'b0 : tail_v;
  always @(posedge clk) begin
    if (rst) begin
      // The two valid bits and nothing else: a channel is empty when
      // nothing in it is valid, and the data behind them is not read.
      head_v <= 1'b0;
      tail_v <= 1'b0;
    end else begin
      // The head loads whenever it will be empty and the tail
      // whenever it is, whatever is offered, so the sender's valid is
      // on the two valid bits and not on every data bit's enable
      // (issue 1321). What a free register takes is read only once its
      // valid says so.
      head_v <= hv1 | push;
      head <= hv1 ? h1 : tx_data;
      tail_v <= tv1 | (push & hv1);
      tail <= tv1 ? tail : tx_data;
    end
  end
  assign rx_data = head_v ? head : {W{1'b0}};
  assign rx_valid = head_v;
  assign tx_ready = ~tail_v;
endmodule
