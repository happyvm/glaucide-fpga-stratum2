// SPDX-License-Identifier: Apache-2.0
// Registered one-word stage for Selected only, in the 25 MHz domain.
// Selection takes at least 167 cycles, the servo needs at most 61,
// and SyncState consumes every valid word. Keep backpressure working
// even if those bounds change. There is no combinational data bypass.
module arty_top_txhdl_chan_selected #(parameter W = 1)(
  input clk,
  input rst,
  input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  reg [W-1:0] head = 0;
  reg head_v = 0;
  wire stalled = head_v && !rx_ready;
  wire next_valid = stalled || tx_valid;
  assign tx_ready = !stalled;
  assign rx_data = head;
  assign rx_valid = head_v;

  always @(posedge clk) begin
    head_v <= !rst && next_valid;
    if (rst || !next_valid)
      head <= 0;
    else if (!stalled)
      head <= tx_data;
  end

`ifdef CHECK_SELECTION
  // The actual fork and readers should never need the second slot.
  always @(posedge clk)
    if (!rst && !tx_ready) $fatal(1, "%m: unexpected Selected stall");
`endif
endmodule
