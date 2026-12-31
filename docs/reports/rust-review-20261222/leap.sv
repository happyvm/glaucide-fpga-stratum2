// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Boot with a recent stratum-1 source and a qualified leap vote.
// All assignments below are one-time deposits. The calendar, LeapApply,
// clock, clock crossings, server and MII then run without any overrides.
module observe;
  `define TB arty_channels_tb
  `define CORE arty_channels_tb.dut.core
  `define STATE arty_channels_tb.dut.core.sync.engine.state
  `define S arty_channels_tb.dut.core.server
  integer n, li;
  reg [31:0] target, midnight;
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
    if (!$value$plusargs("ticks=%d",n)) n = 5750;
    if (!$value$plusargs("li=%d",li)) li = 2;
    midnight = 32'd3644697600;
    `ifdef ORDINARY_DAY
    // Keep LI=0 epoch and interleaving tests outside both month-end
    // reservations. Real leap votes always retain the June 2015 boundary.
    if (li == 0) midnight = midnight + 32'd86400;
    `endif
    target = midnight - (li == 2);
    @(negedge `TB.rst);
    @(negedge `TB.clk);
    // One nominal 100 MHz tick is 0x2af31dc461 units of 2^-64 s.
    `CORE.clock.acc = {target,64'b0} - 96'h2af31dc461 * n;
    `CORE.epoch_time.epoch = 1;
    `CORE.sync.engine.servo.st = 4;
    `STATE.stored_epoch = 1;
    `STATE.t4 = {midnight - 32'd2,32'b0};
    `CORE.sync.engine.servo.update_time = {midnight - 32'd2,32'b0};
    `STATE.v = 1;
    `STATE.s_st = 1;
    `STATE.leap_vote = li[1:0];
  end
  always @(posedge `TB.dut.tsfd) $display("EV %0d tx_sfd",$time);
  always @(posedge `TB.dut.rsfd) $display("EV %0d rx_sfd",$time);
  always @(posedge `CORE.stepped) $display("EV %0d step",$time);
  always @(negedge `CORE.synced) $display("EV %0d unsync",$time);
  always @(posedge `TB.net) if (!`TB.rst) begin
    if (`S.take_m) $display("EV %0d take",$time);
    if (`S.save_ctx) $display("EV %0d save",$time);
    if (`S.done) $display("EV %0d done, sync=%0d stratum=%h",$time,`CORE.synced,`CORE.stratum);
    if (`S.clock_step) $display("EV %0d epoch",$time);
    if (`S.send_o && `S.at40) $display("EV %0d t3 %h",$time,`S.t3);
  end
endmodule
