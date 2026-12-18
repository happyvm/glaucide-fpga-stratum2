// SPDX-License-Identifier: Apache-2.0
// Two-entry channel for the split-clock Arty build. A full buffer
// deasserts ready for the whole cycle, even if a pop is pending.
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
  wire stalled = head_v & ~rx_ready;
  wire next_valid = stalled | tail_v | tx_valid;

  always @(posedge clk) begin
    head_v <= ~rst & next_valid;
    tail_v <= ~rst & stalled & (tail_v | tx_valid);

    // Empty reads must return zero, including the cycle after reset.
    // Use the head's synchronous clear instead of masking its output.
    if (rst || !next_valid)
      head <= 0;
    else if (!stalled)
      head <= tail_v ? tail : tx_data;

    // Speculative writes are invisible until the second slot is valid.
    if (!tail_v)
      tail <= tx_data;
  end

  assign rx_data = head;
  assign rx_valid = head_v;
  assign tx_ready = ~tail_v;
endmodule
