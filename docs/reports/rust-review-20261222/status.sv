// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module observe;
  `define TB arty_channels_tb
  `define CORE arty_channels_tb.dut.core
  `define ENGINE arty_channels_tb.dut.core.sync.engine
  `define STATE arty_channels_tb.dut.core.sync.engine.state
  integer n;
  reg [493:0] choice;
  reg [7:0] last_st;
  reg [7:0] last_slow;
  `ifdef SERVO_EPOCH
  // Synthetic lock predates the first snapshot. Complete that preload
  // only once, after the startup epoch has reached the slow clock.
  always @(negedge `TB.rst) begin
    repeat (18) @(posedge `TB.sync);
    @(negedge `TB.sync);
    if (`CORE.sync.engine.servo.st == 4 && `STATE.v) begin
      if (`CORE.sync.engine.servo.observed_epoch !== `CORE.epoch_time.epoch)
        $fatal(1, "initial slow snapshot is missing");
      `CORE.sync.engine.servo.need_correction = 0;
    end
  end
  `endif
  initial begin
    if (!$value$plusargs("ticks=%d",n)) n = 1490;
    @(negedge `TB.rst);
    @(negedge `TB.clk);
    `CORE.clock.acc = {32'd3644697590,64'b0};
    `CORE.epoch_time.epoch = 1;
    `ENGINE.servo.st = 4;
    `ENGINE.servo.update_time = {32'd3644697588,32'b0};
    `STATE.stored_epoch = 1;
    `STATE.t4 = {32'd3644697588,32'b0};
    `STATE.v = 1;
    `STATE.s_st = 1;
    `STATE.peer = 0;
    `STATE.leap_vote = 0;
    repeat (n) @(posedge `TB.sync);
    @(negedge `TB.sync);
    // Inject only at the input of the real fork to the servo and SyncState.
    // Epoch 1, valid, peer 1, stratum 2, LI=1, zero offset, delay 1 ms.
    choice = 0;
    choice[493:490] = 4'b1101;
    choice[361:298] = 21475348; // Half of MINDISP plus dispersion and precision
    choice[297:290] = 2;
    choice[289:288] = 1;
    choice[287:256] = 32'hc0000201;
    choice[191:128] = 4294967;
    choice[127:64] = 256;
    choice[63:0] = {32'd3644697590,32'b0};
    force `ENGINE.sel_rx_data = choice;
    force `ENGINE.sel_rx_valid = 1;
    @(posedge `TB.sync);
    if (!`ENGINE.sel_rx_ready) $fatal(1,"busy");
    @(negedge `TB.sync);
    release `ENGINE.sel_rx_data;
    release `ENGINE.sel_rx_valid;
  end
  always @(posedge `TB.sync) if (!`TB.rst) begin
    if (`STATE.pop) $display("EV %0d sel",$time);
    if (last_slow !== {`STATE.leap,`STATE.stratum[5:0]}) begin
      $display("EV %0d slow %h %h",$time,{`STATE.leap,`STATE.stratum[5:0]},`STATE.ref_id);
      last_slow <= {`STATE.leap,`STATE.stratum[5:0]};
    end
  end
  always @(posedge `TB.net) if (!`TB.rst) begin
    if (last_st !== `CORE.stratum) begin
      $display("EV %0d net %h %h",$time,`CORE.stratum,`CORE.ref_id);
      last_st <= `CORE.stratum;
    end
    if (`CORE.server.done) $display("EV %0d done %h %h",$time,`CORE.stratum,`CORE.ref_id);
  end
endmodule
