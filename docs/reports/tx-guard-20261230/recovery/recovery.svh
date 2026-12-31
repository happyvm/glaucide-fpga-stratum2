// SPDX-License-Identifier: Apache-2.0
  reg [31:0] target;
  integer lead, vote, steps=0, corrections=0, injections=0, withdrawals=0;
  wire withdraw=$test$plusargs("withdraw");
  reg [63:0] prior_t4;
  initial begin
    repeat (12) @(negedge rx);
    rst = 0;
    repeat (50) @(negedge rx);
    // The first lock and calendar position come from the usual LI fixture.
    if (!$value$plusargs("li=%d",vote)) $fatal(1,"Need +li");
    target = 32'd3644697600 - (vote==2);
    if (!$value$plusargs("lead=%d",lead)) lead=16500;
    repeat (1230) @(negedge rx);
    if (!dut.core.synced || dut.core.stratum!={vote[1:0],6'd2}) $fatal(1,"initial lock");
    next_query(1);
    idle(1000);

    // Advance a *quiet* interval of approximately 20 ms. The
    // ordinary hardware still commands, applies and acknowledges the step.
    @(negedge clk);
    dut.core.clock.acc={target,64'b0} - 96'h2af31dc461 * lead;
    repeat (120) @(negedge rx);
    prior_t4 = dut.core.time_rw[95:32];
    next_query(2); // long ICMPv4 echo followed by the historical request
    next_query(3); // ordinary request still behind the echo
    idle(4096);
    if (vote && !withdraw) begin
        if (dut.core.time_rw[15:0]!==2 || dut.core.synced || steps!=1)
            $fatal(1,"expected one step before alarm");
    end else if (!dut.core.synced || steps!=0)
        $fatal(1,"unexpected step");
    next_query(4); // a separate cache entry preserves the original one
    idle(800);

    if (vote && !withdraw) begin
        majority(1); // late observations from prior generation
        if (corrections || dut.core.synced) $fatal(1,"old sample relocked");
        majority(2); // replace all four histories, restore service
        if (corrections!=1 || !dut.core.synced || dut.core.stratum!==2)
            $fatal(1,"recovery did not reach stratum 2");
    end
    next_query(5); // retry the pre-step cookie
    idle(850);
    next_query(6); // immediate historical retry
    idle(850);

    // Pass the old monotonic floor even after a one-second backstep.
    @(negedge clk);
    dut.core.clock.acc=dut.core.clock.acc + (96'd2 << 64);
    repeat (1100) @(negedge rx);
    next_query(7); // retry old cookie once the floor is clear, form a new pair
    idle(850);
    next_query(8); // require the actual confirmed transmit time from 7
    idle(1100);
    $display("COUNTS %0d %0d %0d %0d", steps, corrections, injections, withdrawals);
    $finish;
  end

  reg last_guard = 0;
  always @(posedge net) if (!rst) begin
      if (last_guard && !dut.core.stratum[5]) $display("OPEN %0d",$time);
      if (dut.core.server.take_m) $display("ADMIT %0d %b",$time,dut.core.stratum[5]);
      last_guard <= dut.core.stratum[5];
  end
  always @(posedge net) if (!rst && dut.core.server.done) begin
      if (dut.core.server.valid_w!==1 || dut.core.server.allowed!==1 ||
          dut.core.server.clock_step!==0)
          $fatal(1,"request already invalid, limited or stale");
      $display("GUARD %0d %b",$time,dut.core.stratum[5]);
  end
  always @(posedge clk) if (!rst && dut.core.clock.step_en) begin
      steps=steps+1;
  end
  always @(posedge net) if (!rst && dut.core.smp_tx_valid && dut.core.smp_tx_ready) begin
      injections=injections+1;
      $display("SAMPLE %0d %0d %0d",$time,dut.core.smp_tx_data[379:364],dut.core.smp_tx_data[363:362]);
  end
  always @(posedge sync) if (!rst && dut.core.sync.engine.servo.ev) begin
      corrections=corrections+1;
      $display("UPDATE %0d %0d %h",$time,dut.core.sync.engine.sv_rx_data[508:493],dut.core.sync.engine.servo.th);
  end
  initial begin
      if ($test$plusargs("withdraw")) begin
          @(negedge rst);
          wait (dut.core.clock.acc[95:64]==target-1 && dut.core.clock.acc[63:32]>32'hfffc0000);
          @(negedge sync);
          dut.core.sync.engine.state.leap_vote=0;
          withdrawals=withdrawals+1;
          $display("WITHDRAW %0d",$time);
      end
  end
  task automatic next_query(input integer id);
    $display("NEXT %0d %0d",id,$time);
    $fflush();
    if ($fscanf(32'h80000000, "%d", n)!=1 || n!=id) $fatal(1,"query index");
    feed("batch.hex");
  endtask
  task automatic idle(input integer ticks);
    repeat(ticks) @(negedge rx);
    if (tx_en || dut.core.tx_path.store.pend || dut.core.tx_path.store.unres ||
        dut.core.stamp_tx_cross.pending || dut.core.net_st_rx_valid)
        $fatal(1,"traffic not drained");
  endtask
  reg [379:0] synthetic;
  task automatic majority(input [15:0] generation);
    integer i;
    begin
      for(i=0;i<16;i=i+1) begin
        @(negedge net);
        while (!dut.core.smp_tx_ready) @(negedge net);
        if (dut.core.smp_tx_valid) $fatal(1,"unexpected native sample");
        synthetic={generation,i[1:0],64'd0,64'd42949673,64'd256,
                   (generation==1 ? prior_t4 + i*64'd86 : dut.core.time_rw[95:32]),
                   8'd1,2'd0,32'h47505300,32'd0,32'd0};
        force dut.core.smp_tx_data=synthetic;
        force dut.core.smp_tx_valid=1;
        @(negedge net);
        release dut.core.smp_tx_valid;
        release dut.core.smp_tx_data;
      end
      repeat(1500) @(negedge sync);
    end
  endtask
  initial #1500000 $fatal(1,"recovery timeout");
endmodule
