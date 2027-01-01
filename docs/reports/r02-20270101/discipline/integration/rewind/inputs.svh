// SPDX-License-Identifier: Apache-2.0
    force dut.core.sync.c_tx_valid=0;
    force dut.core.sync.a_tx_valid=0;
    if (!$value$plusargs("rewind=%d",rewind) || !$value$plusargs("launch=%d",delay_rx)
        || !$value$plusargs("hold=%d",hold) || !$value$plusargs("index=%d",idx)) $fatal(1,"arguments");
    last=idx+((rewind>=512)?72:21);
    repeat(100) @(negedge sync);
    for (integer j=-32; j<=last; j++) begin
      seek(j,0,48);
      sample(j);
      if (j==idx) begin
        #(base+delay_rx-$time); send(1);
        #(base+100000-$time); send(2);
        #(base+140000-$time);
        if (paused) $display("RESUME %0d",$time);
        paused=0;
        repeat(2200) @(negedge sync);
      end else repeat(1370) @(negedge sync);
      if (j==1) begin
        seek(j,100000000,48);
        repeat(1370) @(negedge sync);
      end
      if (j==-1) begin
        send(0);
        repeat(1200) @(negedge sync);
      end
      if (j==last) for(integer n=3; n<6; n++) begin
        send(n);
        repeat(1200) @(negedge sync);
      end
    end
    repeat(2200) @(posedge rx);
    if (tx_en || dut.core.tx_path.store.used!=0 || dut.core.tx_path.store.depth!=0 ||
        dut.core.tx_path.store.pend || dut.core.net_st_rx_valid || paused) $fatal(1,"not drained");
    $display("RESULT %0d %0d %0d %0d %0d %0d %0d",pn,ps,rewind,delay_rx,hold,steps,accepted);
    $finish;
  end
  initial begin #20000000; $fatal(1,"timeout"); end
  `define E dut.core.sync.engine
  `define S dut.core.sync.engine.servo
  `define N dut.core.server
  `define Q dut.core.tx_path.store
  integer last,delay_rx,hold,idx,steps=0,accepted=0,caps=0;
  reg [31:0] rewind;
  integer current=-33;
  localparam integer bias=0,exact=0;
  localparam [95:0] ROUNDING=0;
  reg [379:0] stimulus;
  localparam [95:0] INC=96'd184467440737;
  time last_seek=0,probe=0,base=0;
  longint last_logical=0;
  reg old_sync=0,old_net=0;
  reg [15:0] old_epoch=0;
  reg [95:0] nominal;
  always @(posedge clk) if (!rst) begin
    nominal<=dut.core.clock.acc+dut.core.clock.inc;
    if (dut.core.stepped) begin
      steps++;
      $display("APPLY %0d %h",$time,dut.core.clock.acc-nominal);
    end
    if (`Q.commit && `Q.cookie_data[63:0]!=0) $display("COMMIT %0d %h",$time,`Q.cookie_data);
    if (`Q.sfd_e && `Q.cookie_head[63:0]!=0) begin
      $display("CAP %0d %h %h %b %b",$time,`Q.cookie_head,`Q.capv,`Q.pending,`Q.reject_w);
      caps++;
      if (hold==caps) begin
        paused=1;
        $display("PAUSE %0d",$time);
      end
    end
    if ((`Q.ok_e || `Q.bad_e) && `Q.cookie_head[63:0]!=0)
      $display("RET %0d %h %b",$time,`Q.cookie_head,`Q.ok_e);
  end
  always @(posedge sync) if (!rst) begin
    if (`E.trim!=0) $fatal(1,"unexpected trim");
    if (`E.filter.take_s) begin
      accepted++;
      if (`E.samples_data!=stimulus) $fatal(1,"corrupt sample");
    end
    if (`S.step_en) $display("COMMAND %0d %0d %h",$time,current,`S.step);
    if (`S.epoch!=old_epoch) $display("EPOCH %0d %0d %d %h",$time,current,`S.epoch,`S.now);
    old_epoch<=`S.epoch;
    if (`E.synced!=old_sync) $display("SYNC %0d %b %0d %0d",$time,`E.synced,`E.raw_stratum,current);
    old_sync<=`E.synced;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.synced!=old_net) $display("NET %0d %b %0d %0d",$time,dut.core.synced,`N.stratum,current);
    old_net<=dut.core.synced;
    if (`N.clock_step) $display("CHANGE %0d %0d",$time,`N.epoch);
    if (`N.take_m) $display("META %0d %0d %h %b",$time,`N.n_sport,`N.n_rxts,`N.wrong_epoch);
    if (`N.done) $display("XL %0d %0d %0d %h %h %b %b %b %b %b %b %b",$time,`N.m_sport,
        `N.epoch,`N.xl_lookup,`N.origin,`N.fresh,`N.main_hit,`N.old_hit,`N.cache_ok,`N.go_n,`N.stale,`N.consume);
    if (`N.cancel_m) $display("CANCEL %0d %0d",$time,`N.m_sport);
    if (`N.send_m) $display("OPEN %0d %0d",$time,`N.m_sport);
    if (`N.send_o && `N.at40) $display("T3 %0d %0d %b",$time,`N.m_sport,`N.stale);
    if (`N.send_o && `N.o_last)
      $display("END %0d %0d %b %b %b",$time,`N.m_sport,`N.abort,`N.save_ctx,`N.stale);
    if (dut.core.rx_path.data.full) $fatal(1,"RX full");
  end
