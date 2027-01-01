// SPDX-License-Identifier: Apache-2.0
// Isolated interface test. Four poll misses, no assumptions about the scheduler.
`timescale 1ns/1ps
module sync_fifo_tb;
  reg clk=0, rst=1;
  always #20 clk = !clk;
  initial begin repeat (4) @(negedge clk); rst = 0; end
  integer offered=0, sent=0, received=0, cycle=0, full=0, tails=0;
  wire ready;
  wire valid = !rst && offered < 4;
  arty_top_core_sync_engine dut(
    .clk_sync(clk), .rst_sync(rst), .rst(rst),
    .time_rw(96'b0), .precision(8'hE8), .poll_log2(8'd6),
    .samples_data(380'b0), .samples_valid(1'b0),
    .miss_data({17'b0,offered[1:0]}), .miss_valid(valid), .miss_ready(ready)
  );
  always @(posedge clk) if (!rst) begin
    cycle <= cycle+1;
    if (valid && ready) offered <= offered+1;
    if (dut.st_chan.tail_v) full <= full+1;
    if (dut.st_tx_valid && dut.st_tx_ready) begin
      if (dut.st_tx_data[436:435] !== sent[1:0]) $fatal(1,"filter order");
      $display("push %0d peer %0d tail %b",cycle,sent,dut.st_chan.stalled);
      sent <= sent+1;
      if (dut.st_chan.stalled) tails <= tails+1;
    end
    if (dut.st_rx_valid && dut.st_rx_ready) begin
      if (dut.st_rx_data[436:435] !== received[1:0]) $fatal(1,"selection order");
      $display("pop %0d peer %0d",cycle,received);
      received <= received+1;
    end
    if (received == 4) begin
      if (offered != 4 || sent != 4 || full == 0 || tails == 0) $fatal(1,"missing coverage");
      $display("PASS full_cycles %0d tail_writes %0d",full,tails);
      $finish;
    end
    if (cycle == 5000) $fatal(1,"timeout");
  end
endmodule
