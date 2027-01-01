// SPDX-License-Identifier: Apache-2.0
    // Replace both upstream producers at their registered SYNC channels.
    // Keep requests on the MII pins independent of the Sample stimulus.
    force dut.core.sync.c_tx_valid=0;
    force dut.core.sync.a_tx_valid=0;
    if (!$value$plusargs("sgn=%d",sgn) || !$value$plusargs("launch=%d",delay_rx)
        || !$value$plusargs("bias=%d",bias)) $fatal(1,"arguments");
    if (!$value$plusargs("align=%d",alignment)) alignment=0;
    if (!$value$plusargs("exact=%d",exact)) exact=0;
    repeat(100) @(negedge sync);
    for (integer j=-32; j<=123; j++) begin
      seek(j, (j==122)? 10*ticks:0, (j==122)? 2200+alignment:48);
      sample(j);
      repeat(1370) @(negedge sync);
      if (j==1) begin
        seek(j,100000000,48);
        repeat(1370) @(negedge sync);
      end
      if (j==-1 || j==42 || j==56) begin
        send(j==-1 ? 0 : (j==42 ? 1 : 2));
        repeat(1200) @(negedge sync);
      end
      if (j==122) wait(finished);
    end
    repeat(2200) @(posedge rx);
    if (decisions!=6 || tx_en || dut.core.tx_path.store.used!=0 || dut.core.tx_path.store.depth!=0)
      $fatal(1,"not drained");
    $display("RESULT %0d %0d %0d %0d %0d %0d %0d",pn,ps,sgn,delay_rx,bias,steps,accepted);
    $finish;
  end
  initial begin #20000000; $fatal(1,"timeout"); end
  `define E dut.core.sync.engine
  `define S dut.core.sync.engine.servo
  `define N dut.core.server
  integer sgn,delay_rx,bias,decisions=0,steps=0,accepted=0;
  integer current=-33,alignment,exact;
  // Optional equality control. Restore only the fractional LSBs lost by
  // floor(2^64 / 100 MHz) over the skipped eight 64 s poll intervals.
  localparam [95:0] ROUNDING=(96'd512<<64)-96'd51200000000*96'd184467440737;
  reg [379:0] stimulus;
  localparam [95:0] INC=96'd184467440737;
  time last_seek=0,probe=0,base=0;
  longint last_logical=0;
  reg finished=0;
  // Skip idle time only. Preserve the 96-bit fraction, actual command and
  // epoch supplied by the top, and charge each skipped 10 ns increment.
  task automatic seek(input integer j,input integer ns,input integer warm);
    longint logical_ns,skip;
    begin
      @(negedge sync);
      @(negedge clk);
      current=j;
      logical_ns=(64'sd16_000_000_000*(j+32))+ns-40*warm;
      if (j==-32) begin
        dut.core.clock.acc={32'd3969999488,64'd0}
          -INC*(4*warm-((ps%10==5)?20:16))+INC*bias;
      end else begin
        skip=logical_ns-last_logical-($time-last_seek);
        if (skip<0 || (skip%10)!=0 || dut.core.trim!=0) $fatal(1,"skip %d %d %d",j,skip,dut.core.trim);
        dut.core.clock.acc=dut.core.clock.acc+INC*(skip/10)
          + ((j==122 && exact!=0) ? ROUNDING : 96'd0);
      end
      last_logical=logical_ns;
      last_seek=$time;
      if (j==122) probe=$time+40*warm+20-(10-(ps%10));
      repeat(warm) @(negedge sync);
    end
  endtask
  task automatic sample(input integer j);
    integer peer,rank;
    reg [63:0] off,d,disp,t4;
    begin
      peer=j&3;
      rank=(((j-42)/4)+8-2*peer)%8;
      if (j>=42 && j<122) d=(64'd4294967296*(10+rank))/2000;
      else d=(64'd4294967296*(5+peer))/1000;
      disp=512+((64425*d+64'hffffffff)>>32);
      off=(j<0 || `S.epoch==1) ? 0 : (sgn!=0 ? -64'h100000000 : 64'h100000000);
      t4=`S.now;
      stimulus={`S.epoch,peer[1:0],off,d,disp,t4,8'd1,2'd0,24'h475053,
                (8'h30+peer[7:0]),32'd0,32'd1};
      if (!dut.core.sync.a_tx_ready) $fatal(1,"sample blocked");
      force dut.core.sync.a_tx_data=stimulus;
      force dut.core.sync.a_tx_valid=1;
      base=$time+20;
      $display("INPUT %0d %0d %h %h %d %d",j,base,t4,d,`S.epoch,off);
      @(negedge sync);
      force dut.core.sync.a_tx_valid=0;
      release dut.core.sync.a_tx_data;
    end
  endtask
  task automatic send(input integer i);
    begin
      @(negedge rx);
      for (integer k=1500;k<words;k++) begin
        symbol=feed[k+words*i]; @(negedge rx);
      end
      symbol=0;
    end
  endtask
  initial begin
    wait(probe!=0);
    #(probe-50000-$time);
    send(3);
    #(probe+delay_rx-$time);
    send(4);
    #(probe+66000-$time);
    send(5);
    repeat(1200) @(negedge rx);
    finished=1;
  end
  reg old_sync=0,old_net=0,old_x8=0;
  reg [15:0] old_epoch=0;
  always @(posedge clk) if (!rst && dut.core.step_en) begin
    steps++;
    $display("APPLY %0d %h",$time,dut.core.step);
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
    if (`S.pop)
      $display("POP %0d %0d %h %h %b %b %h",$time,current,`S.now,`S.sel_data[63:0],`S.ev,`S.proc,`S.th);
    if (`S.x8!=old_x8)
      $display("EXP %0d %0d %b %h %h",$time,current,`S.x8,`S.now,`S.corrected_at);
    old_x8<=`S.x8;
    if (`E.synced!=old_sync) $display("SYNC %0d %b %0d %0d %h %h",$time,`E.synced,
        `E.raw_stratum,current,`S.now,`S.corrected_at);
    old_sync<=`E.synced;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.synced!=old_net) $display("NET %0d %b %0d %0d",$time,dut.core.synced,`N.stratum,current);
    old_net<=dut.core.synced;
    if (`N.done && `N.go_n) begin
      decisions++;
      $display("DEC %0d %0d %b %0d %0d %b",$time,`N.m_sport,`N.clock_ok,`N.li,`N.s_out,`N.consume);
    end
    if (`N.send_o && `N.at40) $display("PAIR %0d %h %h",$time,`N.m_rc,`N.t3);
    if (`N.send_o && `N.o_last) $display("END %0d %b %b",$time,`N.abort,`N.save_ctx);
  end
  `undef N
  `undef S
  `undef E
