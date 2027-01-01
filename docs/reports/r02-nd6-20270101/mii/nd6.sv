// SPDX-License-Identifier: Apache-2.0
// Local MII validation, derived from r02-20270101/voisinage/mii.sv.
// The only time skips are in the testbench at falling NET edges.
`timescale 1ns/1ps
module nd6_tb;
  localparam integer SECOND=50000000, TICK=781250, WAIT=67108864, DIV=8388608;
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

  integer active,answer,lead;
  integer elapsed=0,skipped=0,settle=128;
  wire [31:0] tick=dut.core.client.now_t;
  reg [7:0] na[0:97];
  reg [7:0] bytes[0:127];
  integer nib=0,sfd=0,i;
  integer ns=0,udp=0,admitted=0;
  reg [3:0] polled=0,notified=0,retired=0;
  reg injected=0;
  integer seen=0;

  // Print complete frames including preamble and FCS for the independent
  // Python checker. The SFD instant is sampled in 50 MHz clock periods.
  always @(negedge tx) if(!rst) begin
    if(tx_en) begin
      if(nib>=256) $fatal(1,"oversized frame");
      if(nib[0]) bytes[nib/2][7:4]=txd;
      else bytes[nib/2][3:0]=txd;
      if(nib==15) sfd=elapsed;
      nib=nib+1;
    end else if(nib>0) begin
      if(nib[0] || nib<144) $fatal(1,"short/odd frame");
      $write("FRAME %0d ",sfd);
      for(i=0;i<nib/2;i=i+1) $write("%02x",bytes[i]);
      $display("");
      if(bytes[28]===8'd58 && bytes[62]===8'd135) begin
        ns=ns+1;
        if(ns>answer) $fatal(1,"unexpected NS");
      end else if(bytes[28]===8'd17) begin
        if(seen!=1) $fatal(1,"poll before advertisement");
        udp=udp+1;
      end else $fatal(1,"unrelated output frame");
      nib=0;
    end
  end

  // Model an available router only after the selected NS has left
  // the MII. RX and TX clocks continue, including during this response.
  task send_na;
    integer j;
    begin
      $display("INPUT %0d %0d",elapsed,dut.core.icmp6.timeout);
      injected=1;
      repeat(16) @(negedge rx);
      for(j=0;j<98;j=j+1) begin
        @(negedge rx); symbol={1'b1,na[j][3:0]};
        @(negedge rx); symbol={1'b1,na[j][7:4]};
      end
      @(negedge rx); symbol=0;
      repeat(360) @(negedge net);
      if(seen!=1) $fatal(1,"NA not accepted");
    end
  endtask

  integer sent=0,last_end=0,expired=0,end_tick=0;
  integer opened=0;
  integer asks=0;
  wire [3:0] expected=(active==4 ? 4'hf : 4'h1);
  wire ns_end=dut.core.icmp6.send_end && dut.core.icmp6.solicitation;
  always @(posedge net) if(!rst) begin
    elapsed<=elapsed+1;
    if(dut.core.icmp6.rs_go || dut.core.client.req6_valid) admitted=admitted+1;
    if(dut.core.client.fail) asks=asks+1;
    if(dut.core.icmp6.learn_go) begin
      if(!injected || ns!=answer) $fatal(1,"unprompted learning");
      seen=seen+1;
      $display("LEARN %0d %0d",elapsed,dut.core.icmp6.timeout);
    end
    if(dut.core.client.req6_valid) begin
      if(seen!=1 || polled[dut.core.client.ix]) $fatal(1,"early or duplicate poll");
      polled[dut.core.client.ix]=1;
    end
    if(ns_end) begin
      sent=sent+1;
      if(sent>1 && elapsed-last_end<WAIT) $fatal(1,"short NS wait");
      last_end=elapsed;
      $display("END %0d %0d",sent,elapsed);
    end
    if(dut.core.icmp6.resolve_take) begin
      opened=opened+1;
      $display("OPEN %0d",elapsed);
    end
`ifndef BASELINE
    if(dut.core.icmp6.resolve_take && (opened>2 || (opened==2 &&
       (sent!=3 || expired!=1 || notified!==expected || retired!==expected))))
      $fatal(1,"new command before all waiters retired");
    if(dut.core.icmp6.retry) begin
      if(opened!=1 || elapsed-last_end!=WAIT || sent<1 || sent>2)
        $fatal(1,"unexpected retransmission");
      $display("RETRY %0d",elapsed);
    end
    if(ns_end && dut.core.icmp6.attempts!==((sent-1)%3))
      $fatal(1,"attempt was not counted at final transfer");
    if(dut.core.icmp6.exhausted) begin
      if(ns!=3 || sent!=3 || expired!=0 || elapsed-last_end<WAIT)
        $fatal(1,"early or duplicate exhaustion");
      if(dut.core.client.nd_waiters!==expected) $fatal(1,"wrong waiter set");
      expired=expired+1;
      end_tick=tick;
      $display("EXHAUSTED %0d %x %x",elapsed,dut.core.client.nd_active,
               dut.core.client.nd_waiters);
    end
    // At entry to this edge the retained failures must match the old
    // scoreboard. No STEP, KoD or administrative cancellation in this run.
    if(dut.core.client.nd_failed!==(notified & ~retired))
      $fatal(1,"failed poll lost or retained after retirement");
    if(|dut.core.client.nd_unreachable) begin
      if(expired!=1 || |(notified & dut.core.client.nd_unreachable) ||
         |(dut.core.client.nd_unreachable & ~expected)) $fatal(1,"invalid notification");
      notified=notified | dut.core.client.nd_unreachable;
      $display("NOTICE %0d %x",elapsed,dut.core.client.nd_unreachable);
    end
    // The pulse must be immediately visible to SCAN. Unconsumed slots
    // have to survive in nd_failed on the following edge.
    if(dut.core.client.nd_verdict!==(notified & ~retired))
      $fatal(1,"failure verdict not available to the scheduler");
    if(dut.core.client.nd_retire) begin
      if(!notified[dut.core.client.ix] || retired[dut.core.client.ix])
        $fatal(1,"unknown or duplicate failed poll");
      retired[dut.core.client.ix]=1;
    end
    if(sent==4 && ns_end) begin
      if(expired!=1 || notified!==expected || retired!==expected ||
         dut.core.client.nd_failed!==0 || tick-end_tick<128)
        $fatal(1,"NS four did not start a new poll");
    end
`endif
  end

  // Skip only complete idle periods. Stop two NET cycles before the
  // next divider wrap, response timeout or NTP tick. Never skip a frame.
  task advance;
    integer jump;
    begin
      if(admitted!=ns+udp || tx_en || nib!=0) settle=96;
      if(settle>0) settle=settle-1;
      else begin
        jump=TICK-(elapsed%TICK);
        if(DIV-dut.core.client.res_div<jump) jump=DIV-dut.core.client.res_div;
        if(dut.core.icmp6.waiting && WAIT-dut.core.icmp6.timeout<jump)
          jump=WAIT-dut.core.icmp6.timeout;
        if(ns==answer && !injected && lead>0 &&
           WAIT-lead-dut.core.icmp6.timeout<jump)
          jump=WAIT-lead-dut.core.icmp6.timeout;
        if(jump>4) begin
          jump=(jump-2)&32'h7ffffffe;
          // NET falls on a SYS rising edge. Wait until its nonblocking
          // writes have settled before advancing the free-running clock.
          #1;
          dut.core.clock.acc=dut.core.clock.acc+(dut.core.clock.inc*jump*2);
          dut.core.client.res_div=dut.core.client.res_div+jump;
          if(dut.core.icmp6.waiting)
            dut.core.icmp6.timeout=dut.core.icmp6.timeout+jump;
          elapsed=elapsed+jump;
          skipped=skipped+jump;
          settle=60;
        end
      end
      @(negedge net);
    end
  endtask

  initial begin
    if(!$value$plusargs("active=%d",active) || !$value$plusargs("answer=%d",answer))
      $fatal(1,"missing configuration");
    if(!$value$plusargs("lead=%d",lead)) lead=0;
    $readmemh("na.hex",na);
    force dut.core.up0_addr=128'h20010db8009900000000000000000001;
    force dut.core.up1_addr=128'h20010db8009900000000000000000002;
    force dut.core.up2_addr=128'h20010db8009900000000000000000003;
    force dut.core.up3_addr=128'h20010db8009900000000000000000004;
    force dut.core.up0_v6=1;
    force dut.core.up1_v6=1;
    force dut.core.up2_v6=1;
    force dut.core.up3_v6=1;
    force dut.core.up0_en=1;
    if(active==1) begin
      force dut.core.up1_en=0;
      force dut.core.up2_en=0;
      force dut.core.up3_en=0;
    end else begin
      force dut.core.up1_en=1;
      force dut.core.up2_en=1;
      force dut.core.up3_en=1;
    end
    repeat(20) @(negedge net);
    rst=0;
    while(udp<active && elapsed<12*SECOND) begin
      if(ns==answer && !injected && (lead==0 || dut.core.icmp6.timeout>=WAIT-lead))
        send_na();
      advance();
    end
    repeat(400) @(negedge net);
    if(ns!=answer || sent!=ns || udp!=active || admitted!=ns+udp ||
       polled!==expected || nib!=0 || tx_en || seen!=1)
      $fatal(1,"undrained or incomplete");
`ifndef BASELINE
    if(notified!==(answer==4?expected:4'h0) || expired!=(answer==4))
      $fatal(1,"failure accounting");
`endif
    $display("SUMMARY %0d %0d %0d %0d %0d %x %0d %0d",
             asks,ns,udp,seen,expired,notified,elapsed,skipped);
    $finish;
  end
endmodule
