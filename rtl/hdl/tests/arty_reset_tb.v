// SPDX-License-Identifier: Apache-2.0
`timescale 1ns / 1ps
module arty_reset_tb;
  reg clk_sys = 0, clk_net = 0, clk_sync = 0, clk_rx = 0, clk_tx = 0;
  reg locked = 0, rx_on = 0, tx_on = 0;
  wire rst_sys, rst_net, rst_sync, rst_rx, rst_tx;
  always #5 clk_sys = !clk_sys;
  // Exercise both coincident rising edges (the board MMCM) and staggered
  // edges, where a combinational reset path is easier to detect.
  initial begin
    if ($test$plusargs("aligned")) #5 clk_net = 1;
    forever #10 clk_net = !clk_net;
  end
  initial begin
    if ($test$plusargs("aligned")) #5 clk_sync = 1;
    forever #20 clk_sync = !clk_sync;
  end
  always #19 if (rx_on) clk_rx = !clk_rx;
  always #21 if (tx_on) clk_tx = !clk_tx;

  arty_reset dut (
    .clk_sys(clk_sys), .clk_net(clk_net), .clk_sync(clk_sync),
    .clk_rx(clk_rx), .clk_tx(clk_tx), .locked(locked),
    .rst_sys(rst_sys), .rst_net(rst_net), .rst_sync(rst_sync),
    .rst_rx(rst_rx), .rst_tx(rst_tx)
  );

  time sys_edge, net_edge, sync_edge, rx_edge, tx_edge;
  always @(posedge clk_sys)  sys_edge = $time;
  always @(posedge clk_net)  net_edge = $time;
  always @(posedge clk_sync) sync_edge = $time;
  always @(posedge clk_rx)   rx_edge = $time;
  always @(posedge clk_tx)   tx_edge = $time;
  always @(rst_sys)  if ($time > 0 && $time != sys_edge)  $fatal(1, "asynchronous system reset");
  always @(rst_net)  if ($time > 0 && $time != net_edge)  $fatal(1, "asynchronous network reset");
  always @(rst_sync) if ($time > 0 && $time != sync_edge) $fatal(1, "asynchronous discipline reset");
  always @(rst_rx)   if ($time > 0 && $time != rx_edge)   $fatal(1, "asynchronous RX reset");
  always @(rst_tx)   if ($time > 0 && $time != tx_edge)   $fatal(1, "asynchronous TX reset");

  // Four lock synchronizer edges, 160 counter edges, one hold register.
  // Each leaf must release on its first rising edge *after* that point.
  task check_release;
    integer n;
    begin
      for (n = 1; n <= 165; n = n + 1) begin
        @(posedge clk_sys);
        #1 if ({rst_sys, rst_net, rst_sync} !== 3'b111)
          $fatal(1, "early reset release at system edge %0d", n);
      end
      fork
        begin
          @(posedge clk_sys);
          #1 if (rst_sys !== 1'b0) $fatal(1, "late system release");
        end
        begin
          @(posedge clk_net);
          #1 if (rst_net !== 1'b0) $fatal(1, "late network release");
        end
        begin
          @(posedge clk_sync);
          #1 if (rst_sync !== 1'b0) $fatal(1, "late discipline release");
        end
      join
    end
  endtask

  initial begin
    #117 locked = 1;
    check_release;
    if ({rst_rx, rst_tx} !== 2'b11) $fatal(1, "PHY reset escaped without a clock");

    rx_on = 1;
    repeat (3) @(posedge clk_rx);
    #1 if ({rst_rx, rst_tx} !== 2'b11) $fatal(1, "RX released too early");
    @(posedge clk_rx);
    #1 if ({rst_rx, rst_tx} !== 2'b01) $fatal(1, "RX release affected TX");
    tx_on = 1;
    repeat (4) @(posedge clk_tx);
    #1 if ({rst_rx, rst_tx} !== 2'b00) $fatal(1, "TX did not release");

    // Both MII clocks miss the entire reset request, including the startup
    // hold interval. Their local reset must still run once clocks return.
    @(negedge clk_rx) rx_on = 0;
    @(negedge clk_tx) tx_on = 0;
    #2 locked = 0;
    #2 locked = 1;
    wait ({rst_sys, rst_net, rst_sync} === 3'b111);
    if ({rst_rx, rst_tx} !== 2'b00) $fatal(1, "reset changed with PHY clocks stopped");
    wait ({rst_sys, rst_net, rst_sync} === 3'b000);
    rx_on = 1;
    @(posedge clk_rx);
    #1 if (rst_rx !== 1'b0) $fatal(1, "RX assertion bypassed the synchronizer");
    @(posedge clk_rx);
    #1 if ({rst_rx, rst_tx} !== 2'b10) $fatal(1, "RX forgot the pending reset");
    @(posedge clk_rx);
    #1 if (rst_rx !== 1'b1) $fatal(1, "RX reset too short");
    @(posedge clk_rx);
    #1 if (rst_rx !== 1'b0) $fatal(1, "RX did not leave reset");
    tx_on = 1;
    repeat (2) @(posedge clk_tx);
    #1 if (rst_tx !== 1'b1) $fatal(1, "TX forgot the pending reset");
    repeat (2) @(posedge clk_tx);
    #1 if ({rst_rx, rst_tx} !== 2'b00) $fatal(1, "TX did not leave reset");

    // Drop lock while every clock runs. Reassert on local edges, then
    // interrupt the countdown just before it would release the leaves.
    @(negedge clk_sys) locked = 0;
    repeat (3) begin
      @(posedge clk_sys);
      #1 if ({rst_sys, rst_net, rst_sync} !== 3'b000)
        $fatal(1, "lock loss bypassed the reset pipeline");
    end
    @(posedge clk_sys);
    #1 if (rst_sys !== 1'b1) $fatal(1, "system missed lock loss");
    repeat (8) @(posedge clk_sys);
    #1 if ({rst_sys, rst_net, rst_sync, rst_rx, rst_tx} !== 5'b11111)
      $fatal(1, "running domain missed lock loss");
    @(negedge clk_sys) locked = 1;
    repeat (161) @(posedge clk_sys);
    @(negedge clk_sys) locked = 0;
    repeat (6) begin
      @(posedge clk_sys);
      #1 if ({rst_sys, rst_net, rst_sync} !== 3'b111)
        $fatal(1, "interrupted countdown released a domain");
    end
    @(negedge clk_sys) locked = 1;
    check_release;
    repeat (5) @(posedge clk_tx);
    #1 if ({rst_sys, rst_net, rst_sync, rst_rx, rst_tx} !== 5'b00000)
      $fatal(1, "failed to recover after repeated lock loss");
    $display("PASS: local reset timing, repeated lock loss and stopped PHY clocks");
    $finish;
  end
  initial begin
    #10000;
    $fatal(1, "reset sequence timed out");
  end
endmodule
