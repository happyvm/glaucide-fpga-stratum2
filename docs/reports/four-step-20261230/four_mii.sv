// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Use the original leap.sv preload (+li=0), then drive only the two inputs
// of the actual clock. Read the resulting snapshots at the SFD and at take_m.
module four_step;
  `define TB4 arty_channels_tb
  `define D4 `TB4.dut.core
  localparam W = $bits(`D4.epoch_time.epoch);
  // Drive a simultaneous reset, or use the real board's reset distributor.
  // Either interrupt the frame before take_m, or let the server drain it.
  initial if ($test$plusargs("recover")) begin
    @(negedge `TB4.rst);
    wait (`D4.server.time_rw[15] === 1'b1);
    if ($test$plusargs("recover_idle")) begin
      @(posedge `TB4.net);
      while (!`D4.server.done) @(posedge `TB4.net);
    end
    @(negedge `TB4.rx);
`ifdef BOARD_RESET
    `TB4.locked = 0;
`else
    `TB4.rst = 1;
`endif
    $display("EV %0d reset_on", $time);
    // Cover the remainder of the longest request including its FCS.
    repeat (320) @(negedge `TB4.rx);
    if (`D4.epoch_time.epoch !== 0 || `D4.server.time_rw[15:0] !== 0)
      $fatal(1, "generation survived common reset");
`ifdef BOARD_RESET
    if (`TB4.resets !== 5'b11111) $fatal(1, "incomplete reset");
    `TB4.locked = 1;
`else
    `TB4.rst = 0;
`endif
    $display("EV %0d reset_off", $time);
`ifdef BOARD_RESET
    wait (`TB4.resets != 5'b11111);
    $display("EV %0d first_release", $time);
    wait (`TB4.resets == 0);
    $display("EV %0d last_release", $time);
`endif
  end
  integer gap, tail, visible, backward, i;
  integer start_epoch;
  initial begin
    if (!$value$plusargs("start=%d", start_epoch)) $fatal(1, "missing initial tag");
    // Deposit after the original leap.sv preload, before the next rising
    // edge. Subsequent tags derive only from applied clock commands.
    @(negedge `TB4.rst);
    @(negedge `TB4.clk);
    #1;
    `D4.epoch_time.epoch = start_epoch[W-1:0];
    `D4.sync.engine.state.stored_epoch = start_epoch[W-1:0];
  end
  initial begin
    if (!$value$plusargs("gap=%d", gap)) $fatal(1, "missing fast-clock gap");
    if (!$value$plusargs("tail=%d", tail)) $fatal(1, "missing final gap");
    if (!$value$plusargs("visible=%d", visible)) $fatal(1, "missing phase");
    if (!$value$plusargs("backward=%d", backward)) $fatal(1, "missing directions");
    if (gap > 0) begin
      @(negedge `TB4.rst);
      repeat ($test$plusargs("xleave") ? 2 : 1) begin
        @(posedge `TB4.clk);
        while (!`D4.rx_path.egress.is_sfd) @(posedge `TB4.clk);
      end
      // Align with TimeSend. Either the first update or the following one
      // will be sampled for transmission to the network.
      @(negedge `TB4.clk);
      while (`D4.time_network.send.out_valid == visible) @(negedge `TB4.clk);
      for (i = 0; i < 4; i = i+1) begin
        if (i != 0) repeat ((i == 3 ? tail : gap) - 1) @(negedge `TB4.clk);
        force `D4.clock.step_en = 1'b1;
        if (backward[i]) force `D4.clock.step = -96'h1_00000000_00000000;
        else force `D4.clock.step = 96'h1_00000000_00000000;
        @(negedge `TB4.clk);
        release `D4.clock.step_en;
        release `D4.clock.step;
      end
    end
  end

  reg [95:0] nominal;
  always @(posedge `TB4.clk) if (!`TB4.rst) begin
    nominal <= `D4.clock.acc + `D4.clock.inc;
    if (`D4.rx_path.egress.is_sfd)
      $display("TAG capture %0d %0d", $time, `D4.epoch_snapshot[W-1:0]);
    if (`D4.stepped) begin
      case (`D4.clock.acc - nominal)
         96'h1_00000000_00000000: $display("EV %0d forward", $time);
        -96'h1_00000000_00000000: $display("EV %0d backward", $time);
        default: $fatal(1, "unexpected clock correction");
      endcase
      $display("EV %0d applied", $time);
      $display("TAG applied %0d %0d", $time, `D4.epoch_snapshot[W-1:0]);
      if (`D4.time_network.send.out_valid) $display("EV %0d sampled", $time);
    end
  end
  always @(posedge `TB4.net) if (!`TB4.rst && `D4.server.take_m) begin
    $display("TAG meta %0d %0d", $time,
      `D4.server.pick6 ? `D4.server.meta6_data[W-1:0] : `D4.server.meta4_data[W-1:0]);
    $display("TAG network %0d %0d", $time, `D4.server.time_rw[W-1:0]);
  end
endmodule
