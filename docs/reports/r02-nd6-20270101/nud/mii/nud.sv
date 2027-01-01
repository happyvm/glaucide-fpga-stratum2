// SPDX-License-Identifier: Apache-2.0
// Local NUD scenarios on the Arty top. Clock phases, input framing and
// MII sampling follow ../../cache/mii/cache.sv.
`timescale 1ns/1ps
module nud_tb;
  localparam longint SECOND=50000000, TICK=781250, DIV=8388608, WAIT=67108864;
  localparam SHARED=1, DISTINCT=2;
  reg clk=0,net=0,sync=0,rx=0,ref_tx=0,rst=1,stopped=0;
  wire tx=ref_tx && !stopped;
  reg [4:0] symbol=0;
  wire tx_en;
  wire [3:0] txd;
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin #7; forever #20 ref_tx=!ref_tx; end
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1),
    .txd(txd),.tx_en(tx_en));

  longint elapsed=0,skipped=0,sfd=0,resume_at=0,final_deadline=0;
  integer multi=0,uni=0,polls=0,nib=0,i,settle=128,margin,kind;
  integer seconds,at_probe,pause_index,hold,lead,probes=0,replies=0,responses=0;
  reg [7:0] stim[0:1151],bytes[0:127];
  reg [3:0] active=0,stale=0,fresh=0;
  wire [3:0] used={dut.core.nbr.fresh3,dut.core.nbr.fresh2,
                   dut.core.nbr.fresh1,dut.core.nbr.fresh0};
  wire [3:0] provisional={dut.core.nbr.stale3,dut.core.nbr.stale2,
                          dut.core.nbr.stale1,dut.core.nbr.stale0};
  wire [3:0] running=dut.core.nbr.nud_active;
  wire [3:0] pending=dut.core.nbr.nud_pending;

  // Gate TX low once the kth unicast NS has left its producer. Nothing
  // has reached the pins yet. All other clocks, including RX, continue.
  always @(negedge ref_tx) if(!rst) begin
    if(pause_index>0 && probes==pause_index && resume_at==0) begin
      if(tx_en || nib || uni!=pause_index-1 || !dut.core.icmp6.nud_flight)
        $fatal(1,"invalid TX pause");
      stopped<=1;
      resume_at=elapsed+hold;
      $display("PAUSE %0d",elapsed);
    end else if(stopped && elapsed>=resume_at) begin
      if(tx_en || nib || elapsed!=resume_at || uni!=pause_index-1 ||
         !dut.core.icmp6.nud_flight || probes!=pause_index)
        $fatal(1,"unexpected TX during pause");
      stopped<=0;
      $display("RESUME %0d",elapsed);
    end
  end
  always @(posedge tx) if(!rst) begin
    if(dut.mii_tx.underrun || dut.core.tx_path.store.mute) $fatal(1,"TX fault");
    if(dut.mii_tx.sfd) begin
      if(nib!=15) $fatal(1,"unexpected SFD");
      sfd=elapsed;
    end
  end
  always @(negedge tx) if(!rst) begin
    if(tx_en) begin
      if(nib>=256) $fatal(1,"oversized frame");
      if(nib[0]) bytes[nib/2][7:4]=txd;
      else bytes[nib/2][3:0]=txd;
      if(nib==15 && (txd!==4'hd || sfd+1!=elapsed)) $fatal(1,"missing SFD");
      nib=nib+1;
    end else if(nib>0) begin
      if(nib[0] || nib<144) $fatal(1,"short/odd frame");
      $write("FRAME %0d ",sfd);
      for(i=0;i<nib/2;i=i+1) $write("%02x",bytes[i]);
      $display("");
      if(bytes[28]==58 && bytes[62]==135) begin
        if(bytes[8]==8'h33) multi=multi+1;
        else uni=uni+1;
      end else if(bytes[28]==17 && bytes[70][2:0]==3) polls=polls+1;
      else $fatal(1,"unexpected frame");
      nib=0;
    end
  end

  always @(posedge net) if(!rst) begin
    elapsed<=elapsed+1;
    if(dut.core.clock.inc!==96'h2af31dc461 || dut.core.client.poll_log2!==6 ||
       dut.core.nbr.age_div!==elapsed%SECOND || dut.core.client.res_div!==elapsed%DIV)
      $fatal(1,"clock or phase mismatch");
    if(dut.core.client.changed || dut.core.icmp6.failed || dut.core.icmp6.retry ||
       dut.core.nbr.flush) $fatal(1,"unexpected step, timeout or flush");
    if(dut.core.icmp6.first && dut.core.icmp6.take)
      $display("ACCEPT %0d",elapsed);
    if(dut.core.icmp6.ck1)
      $display("RX %0d %0d %0d %0d %0d",elapsed,dut.core.icmp6.is_na,
        dut.core.icmp6.learn_go,dut.core.icmp6.refresh_go,dut.core.icmp6.option_seen);
    if(dut.core.icmp6.nd_result!=0)
      $display("RESULT %0d %0d %032x",elapsed,dut.core.icmp6.nd_result,
        dut.core.icmp6.resolving);
    if(used!=fresh || provisional!=stale || running!=active) begin
      $display("STATE %0d %0d %0d %0d %0d %0d %0d %0d",elapsed,used,
        provisional,running,dut.core.nbr.age0,dut.core.nbr.reach0,
        dut.core.nbr.nud_timer0,dut.core.nbr.nud_count0);
    end
    fresh<=used;
    stale<=provisional;
    active<=running;
    if(dut.core.nbr.lk_take)
      $display("LOOK %0d %0d %032x %012x",elapsed,dut.core.nbr.lfound,
        dut.core.nbr.lookup_data,dut.core.nbr.lmac);
    if(dut.core.client.send_q6)
      $display("SEND %0d %0d",elapsed,dut.core.client.ix);
    if(dut.core.client.confirmed) $display("STAMP %0d",elapsed);
    if(dut.core.icmp6.nud_end) begin
      probes=probes+1;
      $display("END %0d %0d",elapsed,pending);
    end
    if(dut.core.icmp6.sfd_edge) begin
      if(!tx_en || nib<16 || sfd>=elapsed) $fatal(1,"spurious confirmation");
      $display("ACK %0d %0d %0d %0d %0d",elapsed,dut.core.icmp6.nud_flight,
        pending,dut.core.nbr.nud_timer0,dut.core.nbr.nud_count0);
      if(dut.core.icmp6.nud_flight && uni==2) final_deadline=elapsed+WAIT;
    end
    if(stopped && at_probe!=-2 && (pending!=1 ||
       dut.core.nbr.nud_count0!=uni || dut.core.nbr.nud_timer0!=0))
      $fatal(1,"attempt or timer advanced before SFD");
  end

  task inject(input integer index);
    integer j,base;
    begin
      base=index*128;
      if(!stim[base]) $fatal(1,"missing input frame");
      $display("INPUT %0d %0d",elapsed,index);
      repeat(16) @(negedge rx);
      for(j=1;j<=stim[base];j=j+1) begin
        @(negedge rx);symbol={1'b1,stim[base+j][3:0]};
        @(negedge rx);symbol={1'b1,stim[base+j][7:4]};
      end
      @(negedge rx);symbol=0;
      repeat(800) @(negedge net);
      settle=margin;
    end
  endtask

  // Stop before every client tick, cache tick, guard carry, countdown
  // expiry and scheduled stimulus. Nothing is skipped while receiving.
  // A paused TX must contain exactly the NS waiting for the first SFD.
  function automatic longint bound(input longint jump,delta);
    bound=(delta>0 && delta<jump) ? delta : jump;
  endfunction
  // A nonzero x^5 + x^3 + 1 state repeats after 31 NET edges.
  function automatic [4:0] jump_rng(input [4:0] state,input longint jump);
    integer n;
    begin
      for(n=0;n<jump%31;n=n+1) state={state[3:0],state[4]^state[2]};
      jump_rng=state;
    end
  endfunction
  task advance;
    longint jump;
    begin
      if(nib || tx_en || dut.core.client.awaiting_tx || dut.core.client.st ||
         dut.core.client.sc_act || dut.core.icmp6.st || dut.core.icmp6.waiting ||
         dut.core.icmp6.in_flight ||
         (stopped ? dut.core.tx_path.store.depth!=1 :
          (dut.core.tx_path.store.depth || dut.core.lat.remaining || dut.core.icmp6.nud_flight)))
        settle=margin;
      if(settle>0) settle=settle-1;
      else begin
        jump=TICK-elapsed%TICK;
        jump=bound(jump,DIV-dut.core.client.res_div);
        jump=bound(jump,SECOND-dut.core.nbr.age_div);
        jump=bound(jump,dut.core.nbr.nud_timer0);
        jump=bound(jump,dut.core.nbr.nud_timer1);
        jump=bound(jump,dut.core.nbr.nud_timer2);
        jump=bound(jump,dut.core.nbr.nud_timer3);
        jump=bound(jump,dut.core.icmp6.nud_guard);
        if(stopped) jump=bound(jump,resume_at-elapsed);
        if(at_probe==-3 && !replies && final_deadline)
          jump=bound(jump,final_deadline-lead-elapsed);
        if(jump>24) begin
          jump=((jump-12)/8)*8;
          #1;
          dut.core.clock.acc=dut.core.clock.acc+dut.core.clock.inc*jump*2;
          dut.core.client.res_div=dut.core.client.res_div+jump;
          dut.core.nbr.age_div=dut.core.nbr.age_div+jump;
          if(!dut.core.nbr.reach_rng) $fatal(1,"invalid RNG state");
          dut.core.nbr.reach_rng=jump_rng(dut.core.nbr.reach_rng,jump);
          if(!stopped) dut.core.lat.progress=dut.core.lat.progress+jump/2;
          if(dut.core.nbr.nud_timer0) dut.core.nbr.nud_timer0=dut.core.nbr.nud_timer0-jump;
          if(dut.core.nbr.nud_timer1) dut.core.nbr.nud_timer1=dut.core.nbr.nud_timer1-jump;
          if(dut.core.nbr.nud_timer2) dut.core.nbr.nud_timer2=dut.core.nbr.nud_timer2-jump;
          if(dut.core.nbr.nud_timer3) dut.core.nbr.nud_timer3=dut.core.nbr.nud_timer3-jump;
          if(dut.core.icmp6.nud_guard) dut.core.icmp6.nud_guard=dut.core.icmp6.nud_guard-jump;
          elapsed=elapsed+jump;
          skipped=skipped+jump;
          settle=margin;
        end
      end
      @(negedge net);
    end
  endtask

  initial begin
    if(!$value$plusargs("seconds=%d",seconds) || !$value$plusargs("at_probe=%d",at_probe) ||
       !$value$plusargs("margin=%d",margin) || !$value$plusargs("kind=%d",kind) ||
       !$value$plusargs("lead=%d",lead) || !$value$plusargs("pause=%d",pause_index) || !$value$plusargs("hold=%d",hold))
      $fatal(1,"missing arguments");
    $readmemh("input.hex",stim);
    // Private IPv6 peer configuration in place of the four IPv4 peers.
    force dut.core.icmp6.dad_transmits=0;
    if(kind==DISTINCT) begin
      force dut.core.up0_addr=128'hfe800000000000000000000000000001;
      force dut.core.up1_addr=128'hfe800000000000000000000000000003;
      force dut.core.up2_addr=128'hfe800000000000000000000000000004;
      force dut.core.up3_addr=128'hfe800000000000000000000000000005;
    end else begin
      force dut.core.up0_addr=128'h20010db8009900000000000000000001;
      force dut.core.up1_addr=128'h20010db8009900000000000000000002;
      force dut.core.up2_addr=128'h20010db8009900000000000000000003;
      force dut.core.up3_addr=128'h20010db8009900000000000000000004;
    end
    force dut.core.up0_v6=1;
    force dut.core.up1_v6=1;
    force dut.core.up2_v6=1;
    force dut.core.up3_v6=1;
    force dut.core.up0_en=1;
    if(kind) begin
      force dut.core.up1_en=1;
      force dut.core.up2_en=1;
      force dut.core.up3_en=1;
    end else begin
      force dut.core.up1_en=0;
      force dut.core.up2_en=0;
      force dut.core.up3_en=0;
    end
    repeat(20) @(negedge net);
    rst=0;
    while(elapsed<seconds*SECOND) begin
      if(multi>responses) begin
        if(responses>3) $fatal(1,"too many resolutions");
        inject(responses);
        responses=responses+1;
      end else if((kind==DISTINCT && uni>replies) ||
                  (!replies && ((at_probe>0 && uni==at_probe) ||
                                (at_probe==-1 && polls!=0) ||
                                (at_probe==-2 && stopped) ||
                                (at_probe==-3 && final_deadline && elapsed==final_deadline-lead)))) begin
        inject(4+replies);
        replies=replies+1;
      end
      advance();
    end
    if(nib || tx_en || stopped || dut.core.client.awaiting_tx || dut.core.icmp6.waiting ||
       dut.core.icmp6.nud_flight || pending || running || probes!=uni)
      $fatal(1,"incomplete run");
    $display("SUMMARY %0d %0d %0d %0d %0d",elapsed,skipped,multi,uni,polls);
    $finish;
  end
  initial begin #30000000; $fatal(1,"timeout"); end
endmodule
