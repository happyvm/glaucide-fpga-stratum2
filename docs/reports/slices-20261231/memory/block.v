// SPDX-License-Identifier: Apache-2.0
// The write-first output of A holds the head. B writes only while A holds.
module metadata_block #(parameter W = 1)(
  input clk, rst, input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg head_v = 0, tail_v = 0, front = 0;
  wire stalled = head_v & ~rx_ready;
  wire next_valid = stalled | tail_v | tx_valid;
  wire next_front = front ^ (head_v & rx_ready);
  always @(posedge clk) begin
    head_v <= ~rst & next_valid;
    tail_v <= ~rst & stalled & (tail_v | tx_valid);
    front <= ~rst & next_front;
  end
  (* ram_style = "block" *) reg [W-1:0] mem [0:3];
  initial begin
    mem[0] = 0; mem[1] = 0; mem[2] = 0; mem[3] = 0;
  end
  reg [W-1:0] data = 0;

  wire enable = rst || !stalled;
  wire clear = rst || !next_valid;
  wire we = !tail_v && !clear;
  wire [1:0] addr = {clear, next_front};
  wire we_b = !rst && stalled && !tail_v && tx_valid;
  wire back = ~front;
  always @(posedge clk) begin
    if (enable) begin
      if (we) begin
        mem[addr] <= tx_data;
        data <= tx_data;
      end else
        data <= mem[addr];
    end
  end
  always @(posedge clk) begin
    if (we_b)
      mem[{1'b0,back}] <= tx_data;
  end
  assign rx_data = data;
  assign rx_valid = head_v;
  assign tx_ready = ~tail_v;
endmodule
