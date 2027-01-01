// SPDX-License-Identifier: Apache-2.0
    for (integer n=0;n<5;n++) begin
      if (n>0) repeat (2500-words-1) @(negedge rx);
      @(negedge rx);
      for (integer j=0;j<words;j++) begin
        symbol=feed[j+words*n]; @(negedge rx);
      end
      symbol=0;
    end
    repeat(2200) @(posedge rx);
    if (decisions!=5 || commits!=5 || retired!=5 || `Q.used!=0 || `Q.depth!=0 ||
        `Q.pend || dut.core.net_st_rx_valid || tx_en) $fatal(1,"not drained");
    $display("RESULT %0d %0d %0d",pauses,applied_steps,dut.core.server.epoch);
    $finish;
  end
  initial begin #900000; $fatal(1,"timeout"); end
  integer duration,gap,restore,after_ns,pauses=0,applied_steps=0,decisions=0,commits=0,retired=0;
  reg first=0, launched=0, stalled=0;
  localparam [95:0] ONE=96'd1<<64, DELTA=10000*96'h2af31dc461;

  // Pause four times after the first commit. Always freeze TX low.
  initial begin
    if (!$value$plusargs("duration=%d",duration) || !$value$plusargs("gap=%d",gap) ||
        !$value$plusargs("after=%d",after_ns) || !$value$plusargs("restore=%d",restore)) $fatal(1,"arguments");
    forever begin
      #20;
      tx=!tx;
      if (!tx && first && pauses<4 && duration>0) begin
        $display("PAUSE %0d %0d",$time,duration);
        pauses++;
        #(duration);
      end else if (!tx && launched && !stalled && after_ns>0) begin
        stalled=1;
        $display("AFTER %0d %0d",$time,after_ns);
        #(after_ns);
      end
    end
  end

  // Commands at the SYS clock's input only, leaving epoch propagation intact.
  // Short pauses keep the first frame eligible. Rewind 100 us after capture.
  // Long pauses cover the rewind and the next request while TX is still held.
  initial begin
    wait(first);
    if (gap>0) begin
      @(negedge clk);
      for (integer i=0;i<4;i++) begin
        if (i) repeat (gap-1) @(negedge clk);
        if (dut.core.step_en) $fatal(1,"competing command");
        if (!(i%2)) force dut.core.step=ONE;
        else if (i==3 && duration>100) force dut.core.step=-ONE-DELTA;
        else force dut.core.step=-ONE;
        force dut.core.step_en=1;
        @(negedge clk);
        release dut.core.step_en;
        release dut.core.step;
      end
      if (duration<=100) begin
        wait(launched);
        @(negedge clk);
        force dut.core.step=-DELTA;
        force dut.core.step_en=1;
        @(negedge clk);
        release dut.core.step_en;
        release dut.core.step;
      end
      // Separate accelerated reacquisition probe, never used for nominal runs.
      repeat(32) @(negedge sync);
      if (dut.core.synced) $fatal(1,"expected alarm");
      if (restore) begin
        $display("RESTORE %0d",$time);
        dut.core.sync.engine.state.stored_epoch=dut.core.epoch_time.epoch;
        dut.core.sync.engine.state.v=1;
        dut.core.sync.engine.servo.need_correction=0;
      end
    end
  end
  reg [95:0] nominal;
  always @(posedge clk) if (!rst) begin
    nominal<=dut.core.clock.acc+dut.core.clock.inc;
    if (dut.core.stepped) begin
      applied_steps++;
      $display("APPLY %0d %h",$time,dut.core.clock.acc-nominal);
    end
    if (`Q.commit && `Q.cookie_data[63:0]!=0) begin
      first=1;
      commits++;
      $display("COMMIT %0d %h",$time,`Q.cookie_data);
    end
    if (`Q.sfd_e && `Q.cookie_head[63:0]!=0) begin
      launched=1;
      $display("CAP %0d %h %h %b %b",$time,`Q.cookie_head,`Q.capv,`Q.pending,`Q.reject_w);
    end
    if ((`Q.ok_e || `Q.bad_e) && `Q.cookie_head[63:0]!=0) begin
      retired++;
      $display("RET %0d %h %b",$time,`Q.cookie_head,`Q.ok_e);
    end
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.server.clock_step) $display("EPOCH %0d %0d",$time,dut.core.server.epoch);
    if (dut.core.server.done && dut.core.server.go_n) begin
      decisions++;
      $display("XL %0d %0d %0d %h %h %b %b %b %b",$time,dut.core.server.epoch,dut.core.server.vn,
        dut.core.server.xl_lookup,dut.core.server.origin,dut.core.server.fresh,
        dut.core.server.main_hit,dut.core.server.old_hit,dut.core.server.cache_ok);
    end
    if (dut.core.server.send_o && dut.core.server.o_last)
      $display("END %0d %b %b %b",$time,dut.core.server.save_ctx,dut.core.server.stamp_alias,dut.core.server.monotonic);
    if (dut.core.rx_path.data.full) $fatal(1,"RX full");
  end
