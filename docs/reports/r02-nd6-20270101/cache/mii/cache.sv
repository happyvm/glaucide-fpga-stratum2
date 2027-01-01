// SPDX-License-Identifier: Apache-2.0
// MII test of an upstream next hop whose Ethernet address changes.
// Clocks and quiet-window acceleration follow ../../profile/cache.sv.
`timescale 1ns/1ps
module cache_tb;
  localparam longint SECOND=50000000, TICK=781250, DIV=8388608;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  reg [4:0] symbol=0;
  wire tx_en;
  wire [3:0] txd;
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin #7; forever #20 tx=!tx; end
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1),
    .txd(txd),.tx_en(tx_en));

  longint elapsed=0,skipped=0,sfd=0;
  integer ns=0,polls=0,nib=0,i,settle=128,goal,early,margin,kind,retired=0;
  reg [7:0] stim[0:1151],bytes[0:127];
  reg fresh=0;
  // 0: one off-link peer. 1: the same neighbor as a direct peer.
  // 2: two different next hops. 3: four peers sharing the same gateway.
  // 4: a gateway which is also a direct NTP destination.
  localparam DIRECT=1, OTHER=2, SHARED=3, MIXED=4;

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
      if(bytes[28]==58 && bytes[62]==135) ns=ns+1;
      if(bytes[28]==17 && bytes[70][2:0]==3) polls=polls+1;
      nib=0;
    end
  end

  always @(posedge net) if(!rst) begin
    elapsed<=elapsed+1;
    if(dut.core.clock.inc!==96'h2af31dc461 || dut.core.client.poll_log2!==6 ||
       dut.core.nbr.age_div!==elapsed%SECOND || dut.core.client.res_div!==elapsed%DIV)
      $fatal(1,"clock or phase mismatch");
    if(dut.core.client.changed || dut.core.icmp6.failed || dut.core.icmp6.retry ||
       dut.core.nbr.flush || (kind!=OTHER && dut.core.nbr.v1) || dut.core.nbr.v2 || dut.core.nbr.v3)
      $fatal(1,"unexpected step, timeout, flush or bank");
    if(dut.core.icmp6.ck1)
      $display("RX %0d %0d %0d %0d %0d %0d",elapsed,dut.core.icmp6.is_na,
        dut.core.icmp6.waiting,dut.core.icmp6.learn_go,dut.core.icmp6.ns_reply,
        dut.core.icmp6.option_seen);
    if(dut.core.icmp6.nd_result!=0)
      $display("RESULT %0d %0d %032x",elapsed,dut.core.icmp6.nd_result,
        dut.core.icmp6.resolving);
    if(dut.core.nbr.w0 || dut.core.nbr.w1)
      $display("WRITE %0d %0d",elapsed,dut.core.nbr.w1);
    if(dut.core.nbr.fresh0!=fresh)
      $display("CACHE %0d %0d %0d %012x %0d %0d",elapsed,dut.core.nbr.fresh0,
        dut.core.nbr.age0,dut.core.nbr.mac0,dut.core.nbr.stale0,dut.core.nbr.router0);
    fresh<=dut.core.nbr.fresh0;
    if(dut.core.nbr.lk_take)
      $display("LOOK %0d %0d %0d %012x %0d",elapsed,dut.core.nbr.lfound,
        dut.core.nbr.age0,dut.core.nbr.lmac,dut.core.nbr.stale0);
    if(dut.core.client.nd_retire) begin
      retired=retired+1;
      $display("RETIRED %0d %0d",elapsed,dut.core.client.no_route);
    end
    if(dut.core.client.confirmed) $display("STAMP %0d",elapsed);
    if(dut.core.icmp6.sfd_edge) $display("ACK %0d",elapsed);
  end

  task inject(input integer index);
    integer j,base;
    begin
      base=index*128;
      $display("INPUT %0d %0d",elapsed,index);
      repeat(16) @(negedge rx);
      for(j=1;j<=stim[base];j=j+1) begin
        @(negedge rx);symbol={1'b1,stim[base+j][3:0]};
        @(negedge rx);symbol={1'b1,stim[base+j][7:4]};
      end
      @(negedge rx);symbol=0;
      repeat(1200) @(negedge net);
      $display("AFTER %0d %0d %0d %012x %0d %0d",elapsed,index,dut.core.nbr.age0,
        dut.core.nbr.mac0,dut.core.nbr.stale0,dut.core.nbr.router0);
      $display("STATE %0d %0d %0d %0d %0d %0d %032x %032x",elapsed,index,
        dut.core.icmp6.waiting,dut.core.nbr.fresh0,dut.core.nbr.fresh1,
        dut.core.nbr.rr,dut.core.nbr.ip0,dut.core.nbr.ip1);
      settle=margin;
    end
  endtask

  // Stop before every 1/64 s client tick, cache tick or guard carry.
  // Never advance age, cache flags or packet state by hand.
  task advance;
    longint jump,delta;
    begin
      if(nib || tx_en || dut.core.tx_path.store.depth || dut.core.client.awaiting_tx ||
         dut.core.lat.remaining || dut.core.client.st || dut.core.client.sc_act ||
         dut.core.icmp6.st || dut.core.icmp6.waiting || dut.core.icmp6.in_flight ||
         dut.core.client.nd_active) settle=margin;
      if(settle>0) settle=settle-1;
      else begin
        jump=TICK-elapsed%TICK;
        delta=DIV-dut.core.client.res_div;
        if(delta<jump) jump=delta;
        delta=SECOND-dut.core.nbr.age_div;
        if(delta<jump) jump=delta;
        if(jump>24) begin
          jump=((jump-12)/8)*8;
          #1;
          dut.core.clock.acc=dut.core.clock.acc+dut.core.clock.inc*jump*2;
          dut.core.client.res_div=dut.core.client.res_div+jump;
          dut.core.nbr.age_div=dut.core.nbr.age_div+jump;
          dut.core.lat.progress=dut.core.lat.progress+jump/2;
          elapsed=elapsed+jump;
          skipped=skipped+jump;
          settle=margin;
        end
      end
      @(negedge net);
    end
  endtask

  initial begin
    if(!$value$plusargs("goal=%d",goal) || !$value$plusargs("early=%d",early) ||
       !$value$plusargs("margin=%d",margin)) $fatal(1,"missing arguments");
    if(!$value$plusargs("kind=%d",kind)) $fatal(1,"unknown topology");
    $readmemh("input.hex",stim);
    // Private simulation profile, four IPv4 peers replaced by IPv6 peers.
    // The local DAD engine is intentionally disabled for upstream IPv6.
    force dut.core.icmp6.dad_transmits=0;
    if(kind==DIRECT)
      force dut.core.up0_addr=128'hfe800000000000000000000000000001;
    else
      force dut.core.up0_addr=128'h20010db8009900000000000000000001;
    if(kind==OTHER)
      force dut.core.up1_addr=128'hfe800000000000000000000000000003;
    else if(kind==MIXED)
      force dut.core.up1_addr=128'hfe800000000000000000000000000001;
    else
      force dut.core.up1_addr=128'h20010db8009900000000000000000002;
    force dut.core.up2_addr=128'h20010db8009900000000000000000003;
    force dut.core.up3_addr=128'h20010db8009900000000000000000004;
    force dut.core.up0_v6=1;
    force dut.core.up1_v6=1;
    force dut.core.up2_v6=1;
    force dut.core.up3_v6=1;
    force dut.core.up0_en=1;
    if(kind==OTHER || kind==SHARED || kind==MIXED) force dut.core.up1_en=1;
    else force dut.core.up1_en=0;
    if(kind==SHARED) begin
      force dut.core.up2_en=1;
      force dut.core.up3_en=1;
    end else begin
      force dut.core.up2_en=0;
      force dut.core.up3_en=0;
    end
    repeat(20) @(negedge net);
    rst=0;
    while(ns==0) @(negedge net);
    // Unknown addresses, then a response without TLLA while INCOMPLETE.
    if(stim[512]) inject(4);
    if(stim[640]) inject(5);
    if(stim[768]) inject(6);
    inject(0);
    if(kind==OTHER) while(ns<2) advance();
    if(!early) while(polls<(kind==SHARED ? 4 : 1)) advance();
    inject(1);
    if(stim[384]) inject(3);
    if(stim[1024]) begin
      while(ns<2) advance();
      inject(8);
    end
    if(stim[896]) begin
      while(ns<2) advance();
      inject(2);
      while(!retired && elapsed<5*SECOND) advance();
      if(retired!=1 || polls!=1 || ns!=2) $fatal(1,"host used as a router");
      inject(7);
    end
    while(polls<goal && elapsed<10*SECOND) begin
      if(ns==2 && dut.core.icmp6.waiting && stim[256]) inject(2);
      advance();
    end
    repeat(200) @(negedge net);
    if(polls!=goal || nib || tx_en || dut.core.client.awaiting_tx || dut.core.icmp6.waiting)
      $fatal(1,"incomplete run");
    $display("SUMMARY %0d %0d %0d %0d",elapsed,skipped,ns,polls);
    $finish;
  end
  initial begin #20000000; $fatal(1,"timeout"); end
endmodule
