// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module event_channel_case #(parameter W = 1)(output reg done = 0);
  reg clk = 0;
  always #5 clk = !clk;
  reg rst = 1, tx_valid = 0, rx_ready = 0;
  reg [W-1:0] tx_data = 0;
  wire tx_ready, rx_valid;
  wire [W-1:0] rx_data;
  arty_top_txhdl_chan_event #(.W(W)) dut(.*);

  reg occupied = 0;
  reg [W-1:0] expected = 0;
  reg [31:0] rnd = 32'h12345678;
  integer accepted = 0, delivered = 0, discarded = 0;
  integer cycle, bit_index;
  initial begin
    for (cycle = 0; cycle < 5000; cycle = cycle + 1) begin
      @(negedge clk);
      // Include a reset while the channel is occupied and long receiver stalls.
      rst = cycle == 0 || cycle == 2001;
      rnd = rnd ^ (rnd << 13);
      rnd = rnd ^ (rnd >> 17);
      rnd = rnd ^ (rnd << 5);
      tx_valid = rnd[0];
      rx_ready = rnd[1] && cycle % 79 >= 17;
      for (bit_index = 0; bit_index < W; bit_index = bit_index + 1)
        tx_data[bit_index] = rnd[bit_index % 32] ^ ((bit_index / 32) & 1);
      #1;
      if (tx_ready !== !occupied || rx_valid !== occupied || rx_data !== expected)
        $fatal(1, "W=%0d channel mismatch at cycle %0d", W, cycle);
      if (rst) begin
        if (occupied) discarded = discarded + 1;
        occupied = 0;
        expected = 0;
      end else if (occupied && rx_ready) begin
        delivered = delivered + 1;
        occupied = 0;
        expected = 0;
      end else if (!occupied && tx_valid) begin
        accepted = accepted + 1;
        occupied = 1;
        expected = tx_data;
      end
    end
    @(negedge clk);
    tx_valid = 0;
    rx_ready = 1;
    if (occupied) delivered = delivered + 1;
    @(negedge clk);
    if (rx_valid || rx_data !== {W{1'b0}} || accepted != delivered + discarded || delivered < 500)
      $fatal(1, "W=%0d incomplete channel accounting", W);
    done = 1;
  end
endmodule

module arty_event_channel_tb;
  wire d1, d140, d438;
  event_channel_case #(.W(1)) a(d1);
  event_channel_case #(.W(140)) b(d140);
  event_channel_case #(.W(438)) c(d438);
  initial begin
    wait(d1 && d140 && d438);
    $display("PASS: one-entry event channels, widths 1, 140, 438");
    $finish;
  end
endmodule
