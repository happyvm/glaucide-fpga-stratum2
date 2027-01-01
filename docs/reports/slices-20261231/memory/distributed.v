// SPDX-License-Identifier: Apache-2.0
// Two live rows. Read the immutable zero row when the queue is empty.
module metadata_distributed #(parameter W = 1)(
  input clk, rst, input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg head_v = 0, tail_v = 0, front = 0;
  wire stalled = head_v & ~rx_ready;
  wire pop = head_v & rx_ready;
  wire push = tx_valid & ~tail_v;
  wire slot = front ^ head_v;
  (* ram_style = "distributed" *) reg [W-1:0] mem [0:3];
  initial begin
    mem[0] = 0; mem[1] = 0; mem[2] = 0; mem[3] = 0;
  end
  always @(posedge clk) begin
    head_v <= ~rst & (stalled | tail_v | tx_valid);
    tail_v <= ~rst & stalled & (tail_v | tx_valid);
    front <= ~rst & (front ^ pop);
    if (push) mem[{1'b0,slot}] <= tx_data;
  end
  assign rx_data = mem[{~head_v,front}];
  assign rx_valid = head_v;
  assign tx_ready = ~tail_v;
endmodule
