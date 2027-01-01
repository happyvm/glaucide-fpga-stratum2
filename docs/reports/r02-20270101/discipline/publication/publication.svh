// SPDX-License-Identifier: Apache-2.0
    // No preloaded status, time, servo state, lock or frequency.
    for (integer n=0;n<6;n++) begin
      if (n>0) repeat (2500-words-1) @(negedge rx);
      @(negedge rx);
      for (integer j=0;j<words;j++) begin
        symbol=(sparse && n>=2 && n<=4) ? 0 : feed[j+words*n]; @(negedge rx);
      end
      symbol=0;
    end
    repeat(2200) @(posedge rx);
    if (decisions!=(sparse ? 3 : 6) || tx_en || dut.core.tx_path.store.used!=0 || dut.core.tx_path.store.depth!=0)
      $fatal(1,"not drained");
    $display("RESULT %0d %0d %0d %0d %0d %0d %0d",pn,ps,sgn,lead,recur,sparse,lag);
    $finish;
  end
  initial begin #900000; $fatal(1,"timeout"); end
  `define E dut.core.sync.engine
  `define S dut.core.sync.engine.servo
  `define N dut.core.server
  reg [508:0] pick;
  integer sgn,lead,recur,sparse,lag;
  time meta0=0,decision0=0,meta1=0;
  integer decisions=0, metas=0;
  localparam [63:0] BAD=(64'd1000<<32)+1;
  task automatic select_offset(input [63:0] angle);
    begin
      @(negedge sync);
      if (!`E.sel_tx_ready || `E.sel_tx_valid) $fatal(1,"unexpected producer");
      pick=0;
      pick[508:493]=`S.epoch;
      pick[492]=1;
      pick[489:426]=angle;
      pick[297:290]=1;
      pick[63:0]=`S.now;
      force `E.sel_tx_data=pick;
      force `E.sel_tx_valid=1;
      @(negedge sync);
      release `E.sel_tx_valid;
      release `E.sel_tx_data;
    end
  endtask
  initial begin
    if (!$value$plusargs("sgn=%d",sgn) || !$value$plusargs("lead=%d",lead) ||
        !$value$plusargs("recur=%d",recur) || !$value$plusargs("sparse=%d",sparse) ||
        !$value$plusargs("lag=%d",lag)) $fatal(1,"arguments");
    wait(!rst);
    repeat (100) @(posedge sync);
    repeat (5) begin
      select_offset(0);
      repeat (100) @(posedge sync);
    end
    if (!dut.core.synced || `S.state!=4) $fatal(1,"not locked");
    wait(meta1!=0);
    if (decision0<=meta0+lead) $fatal(1,"lead");
    #(decision0-meta0-lead+lag);
    select_offset(sgn ? -BAD : BAD);
    if (sparse) #100000; else wait(decisions==3);
    select_offset(0);
    if (sparse) #100000; else wait(decisions==4);
    if (recur) begin
      select_offset(sgn ? BAD : -BAD);
      repeat (100) @(posedge sync);
    end
    select_offset(0);
    if (recur) begin
      wait(decisions==5);
      select_offset(0);
    end
  end
  reg [2:0] old_state=0;
  reg old_lock=0,old_sync=0,old_net=0,old_first=0;
  always @(posedge sync) if (!rst) begin
    if (`S.pop)
      $display("POP %0d %h %h %b %b %b %b",$time,`S.th,`S.sel_data[63:0],`S.ev,
        `S.panic_start,`S.clean,`S.proc);
    if (`S.state!=old_state || `S.synced!=old_lock || `S.panic_first!=old_first)
      $display("SERVO %0d %0d %b %b %b",$time,`S.state,`S.synced,`S.panic_hold,`S.panic_first);
    old_state<=`S.state;
    old_first<=`S.panic_first;
    old_lock<=`S.synced;
    if (`E.synced!=old_sync) $display("SYNC %0d %b %0d",$time,`E.synced,`E.raw_stratum);
    old_sync<=`E.synced;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.synced!=old_net) $display("NET %0d %b %0d",$time,dut.core.synced,`N.stratum);
    old_net<=dut.core.synced;
    if (`N.take_m) begin
      if (metas==0) meta0=$time;
      if (metas==1) meta1=$time;
      metas++;
      $display("META %0d %b",$time,`N.clock_ok);
    end
    if (`N.done && `N.go_n) begin
      if (decisions==0) decision0=$time;
      decisions++;
      $display("DEC %0d %0d %b %0d %0d %b",$time,`N.m_sport,`N.clock_ok,`N.li,`N.s_out,`N.consume);
    end
    if (`N.record_stamp) $display("STAMP %0d %h",$time,`N.tx_stamp);
    if (`N.send_o && `N.at40) $display("PAIR %0d %h %h",$time,`N.m_rc,`N.t3);
    if (`N.send_o && `N.o_last) $display("END %0d %b %b",$time,`N.abort,`N.save_ctx);
  end
  always @(posedge clk) if (!rst && dut.core.step_en) $fatal(1,"step");
  `undef N
  `undef S
  `undef E
