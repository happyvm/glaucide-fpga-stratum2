// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Supplement leap.sv (+li=0) and step_mii.sv. Inject at the clock command
// inputs only. Adjacent steps stress the clock feed beyond normal servo timing.
module double_step;
  `define TB_D arty_channels_tb
  `define D `TB_D.dut.core
  localparam W = `EPOCH_WIDTH;
  integer gap, visible, back1, back2;
  initial begin
    if ($bits(`D.epoch_time.epoch) != W) $fatal(1, "wrong generation width");
    if (!$value$plusargs("gap=%d", gap)) $fatal(1, "missing gap");
    if (!$value$plusargs("visible=%d", visible)) $fatal(1, "missing phase");
    if (!$value$plusargs("back1=%d", back1)) $fatal(1, "missing first sign");
    if (!$value$plusargs("back2=%d", back2)) $fatal(1, "missing second sign");
    if (gap > 0) begin
      @(negedge `TB_D.rst);
      @(posedge `TB_D.clk);
      while (!`D.rx_path.egress.is_sfd) @(posedge `TB_D.clk);
      // In interleaved mode the first exchange primes the cache.
      if ($test$plusargs("xleave")) begin
        @(posedge `TB_D.clk);
        while (!`D.rx_path.egress.is_sfd) @(posedge `TB_D.clk);
      end
      // A command becomes visible to TimeSend on the following fast clock.
      // Set phase so it samples either the first jump or just the combined one.
      @(negedge `TB_D.clk);
      while (`D.time_network.send.out_valid == visible) @(negedge `TB_D.clk);
      force `D.clock.step_en = 1'b1;
      if (back1) force `D.clock.step = -96'h1_00000000_00000000;
      else force `D.clock.step = 96'h1_00000000_00000000;
      @(negedge `TB_D.clk);
      release `D.clock.step_en;
      release `D.clock.step;
      repeat (gap - 1) @(negedge `TB_D.clk);
      force `D.clock.step_en = 1'b1;
      if (back2) force `D.clock.step = -96'h1_00000000_00000000;
      else force `D.clock.step = 96'h1_00000000_00000000;
      @(negedge `TB_D.clk);
      release `D.clock.step_en;
      release `D.clock.step;
    end
  end

  // Count clock updates on edges, including adjacent assertions of stepped.
  reg [95:0] nominal;
  always @(posedge `TB_D.clk) if (!`TB_D.rst) begin
    nominal <= `D.clock.acc + `D.clock.inc;
    if (`D.rx_path.egress.is_sfd)
      $display("TAG capture %0d %0d", $time, `D.epoch_snapshot[W-1:0]);
    if (`D.stepped) begin
      case (`D.clock.acc - nominal)
         96'h1_00000000_00000000: $display("EV %0d forward", $time);
        -96'h1_00000000_00000000: $display("EV %0d backward", $time);
        default: $fatal(1, "unexpected clock correction");
      endcase
      $display("EV %0d applied", $time);
      $display("TAG applied %0d %0d", $time, `D.epoch_snapshot[W-1:0]);
      if (`D.time_network.send.out_valid) $display("EV %0d sampled", $time);
    end
  end
  always @(posedge `TB_D.net) if (!`TB_D.rst && `D.server.take_m) begin
    $display("TAG meta %0d %0d", $time,
      `D.server.pick6 ? `D.server.meta6_data[W-1:0] : `D.server.meta4_data[W-1:0]);
    $display("TAG network %0d %0d", $time, `D.server.time_rw[W-1:0]);
  end
endmodule
