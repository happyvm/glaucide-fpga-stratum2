// SPDX-License-Identifier: Apache-2.0
// Test-only boot, as in rust-review-20261222/leap.sv. Leave the low
// accumulator bits running for an independent pin-time reference.
  localparam [31:0] epoch0=32'd3644784300;
  initial begin
    @(negedge rst);
    @(negedge clk);
    dut.core.clock.acc[95:64]=epoch0;
    dut.core.epoch_time.epoch=1;
    dut.core.sync.engine.servo.st=4;
    dut.core.sync.engine.state.stored_epoch=1;
    dut.core.sync.engine.state.t4={epoch0-32'd2,32'b0};
    dut.core.sync.engine.servo.update_time={epoch0-32'd2,32'b0};
    dut.core.sync.engine.state.v=1;
    dut.core.sync.engine.state.s_st=1;
    dut.core.sync.engine.state.leap_vote=0;
    repeat (18) @(posedge sync);
    @(negedge sync);
    if (dut.core.sync.engine.servo.st==4 && dut.core.sync.engine.state.v) begin
      if (dut.core.sync.engine.servo.observed_epoch!==dut.core.epoch_time.epoch)
        $fatal(1,"initial slow snapshot is missing");
      dut.core.sync.engine.servo.need_correction=0;
    end
  end
  always @(posedge net) if (!rst && take && !dut.core.synced) $fatal(1,"not locked");
