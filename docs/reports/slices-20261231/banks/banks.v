// SPDX-License-Identifier: Apache-2.0
// Two register banks. Only the read selector moves when the head is taken.
module metadata_banks #(parameter W = 1)(
  input clk, rst, input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg [W-1:0] bank0 = 0, bank1 = 0;
  reg head_v = 0, tail_v = 0, front = 0;
  wire stalled = head_v & ~rx_ready;
  wire pop = head_v & rx_ready;
  wire push = tx_valid & ~tail_v;
  // Empty: fill the front bank. One item: write the other bank even on pop.
  // Full: the reference blocks the input for the entire cycle.
  wire slot = front ^ head_v;
  always @(posedge clk) begin
    head_v <= ~rst & (stalled | tail_v | tx_valid);
    tail_v <= ~rst & stalled & (tail_v | tx_valid);
    front <= ~rst & (front ^ pop);
    if (push & ~slot) bank0 <= tx_data;
    if (push &  slot) bank1 <= tx_data;
  end
  // Invalid and reset-time writes are unobservable. Empty reads must be zero.
  assign rx_data = head_v ? (front ? bank1 : bank0) : {W{1'b0}};
  assign rx_valid = head_v;
  assign tx_ready = ~tail_v;
endmodule
