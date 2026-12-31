// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Offline injection at the input of the real selection fork. Only the
// precondition and the single expiry / loss of lock are accelerated.
module grace;
  `define TB arty_channels_tb
  `define CORE arty_channels_tb.dut.core
  `define ENGINE arty_channels_tb.dut.core.sync.engine
  `define STATE arty_channels_tb.dut.core.sync.engine.state
  integer n, vote, unlock;
  reg watch = 0;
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
    if (!$value$plusargs("ticks=%d",n)) $fatal(1,"ticks");
    if (!$value$plusargs("vote=%d",vote)) $fatal(1,"vote");
    if (!$value$plusargs("unlock=%d",unlock)) $fatal(1,"unlock");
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
    `STATE.leap_vote = vote[1:0];
    repeat (n-12) @(posedge `TB.sync);
    @(negedge `TB.sync);
    if ({`CORE.synced,`CORE.stratum} !== {1'b1,vote[1:0],6'd2}) $fatal(1,"initial net state");
    watch = 1;
    force `ENGINE.sel_rx_data = {1'b1,493'b0};
    force `ENGINE.sel_rx_valid = 1;
    @(posedge `TB.sync);
    if (!`ENGINE.sel_rx_ready) $fatal(1,"selection busy");
    @(negedge `TB.sync);
    release `ENGINE.sel_rx_data;
    release `ENGINE.sel_rx_valid;
    repeat (11) @(negedge `TB.sync);
    if (!`STATE.selection_pending || !`STATE.discipline_ok) $fatal(1,"no grace");
    if (unlock) `ENGINE.servo.st = 0;
    else `STATE.selection_lost_at = `STATE.now - 64'd429496729;
    @(posedge `TB.sync);
    if ((unlock ? !`STATE.servo_synced : `STATE.expired) !== 1) $fatal(1,"missing trigger");
    $display("EDGE %0d",$time);
  end
  always @(posedge `TB.sync) if (watch) begin
    if (`STATE.synced && `STATE.leap !== vote[1:0]) $display("MIXED slow %0d",$time);
    if (!`STATE.synced) watch <= 0;
  end
  reg started = 0, alarm = 0;
  always @(posedge `TB.net) begin
    if (watch) started <= 1;
    if (started && !alarm) begin
      if (`CORE.synced && `CORE.stratum !== {vote[1:0],6'd2}) $display("MIXED net %0d",$time);
      if (!`CORE.synced) begin
        alarm <= 1;
        $display("ALARM %0d",$time);
      end
    end
    if (`CORE.server.done) $display("DONE %0d",$time);
  end
endmodule
