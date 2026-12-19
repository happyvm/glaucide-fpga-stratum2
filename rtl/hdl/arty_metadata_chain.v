// SPDX-License-Identifier: Apache-2.0
// Two consecutive two-entry queues with an identity/combinational metadata
// adapter between them. The logical occupancies preserve both registered
// handshake boundaries and every bubble of the original implementation.
module arty_top_txhdl_chan_chain #(parameter W = 1)(
  input clk, rst,
  input [W-1:0] tx_data, input tx_valid, output tx_ready,
  output [W-1:0] rx_data, output rx_valid, input rx_ready
);
  (* ram_style = "distributed" *) reg [W-1:0] storage [0:3];
  reg [1:0] first = 0, second = 0;
  reg [1:0] wr = 0, rd = 0;
  reg [W-1:0] head = 0;
  wire push = tx_valid & tx_ready;
  wire transfer = first != 0 && second != 2;
  wire pop = rx_valid & rx_ready;
  wire [1:0] next_second = second + transfer - pop;
  wire [1:0] read_addr = rd + pop;

  assign tx_ready = first != 2;
  assign rx_valid = second != 0;
  assign rx_data = head;

  always @(posedge clk) begin
    if (rst) begin
      first <= 0;
      second <= 0;
      wr <= 0;
      rd <= 0;
      head <= 0;
    end else begin
      first <= first + push - transfer;
      second <= next_second;
      if (push) begin
        storage[wr] <= tx_data;
        wr <= wr + 1'b1;
      end
      if (pop) rd <= rd + 1'b1;
      if (next_second == 0) head <= 0;
      else if (pop || second == 0) head <= storage[read_addr];
    end
  end
endmodule
