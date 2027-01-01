// SPDX-License-Identifier: Apache-2.0
// Local MII validation, based on ../confirmed/mii/nd6.sv.
// The only time skips are in the testbench at falling NET edges.
`timescale 1ns/1ps
module nd6_tb;
  localparam integer SECOND=50000000, TICK=781250, WAIT=67108864, DIV=8388608;
  reg clk=0,net=0,sync=0,rx=0,ref_tx=0,rst=1;
  reg stopped=0;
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


  localparam longint SECOND64=50000000;
  integer active,warm;
  longint elapsed=0,skipped=0,stop1,resume1,stop2,resume2;
  integer settle=100,sent=0,opened=0,queued=0,confirmed=0,seen=0;
  integer ns=0,udp=0,admitted=0,nib=0,i;
  longint sfd=0;
  reg [7:0] na[0:97], bytes[0:127];
  integer focus,stops=0,extra=0,retries=0;
  reg previous=0;
  wire ns_end=dut.core.icmp6.send_end && dut.core.icmp6.solicitation;

  always @(negedge ref_tx) if(!rst) begin
    if((warm && elapsed==stop1) || elapsed==stop2) begin
      if(stopped || tx_en || nib!=0 || dut.core.tx_path.store.depth!=0)
        $fatal(1,"stop outside idle TX");
      stopped<=1;
      stops=stops+1;
      $display("STOP %0d",elapsed);
    end
    if((warm && elapsed==resume1) || elapsed==resume2) begin
      if(!stopped || tx_en) $fatal(1,"invalid TX resume");
      stopped<=0;
      $display("RESUME %0d %0d %0d %0d %0d %0d",elapsed,dut.core.nbr.age0,
        dut.core.client.awaiting_tx,dut.core.client.tx_mature,
        dut.core.tx_path.store.depth,dut.core.client.nd_active);
    end
  end
  // Date the SFD on the rising TX edge that launches D, then verify the
  // stable MII nibble on the next falling edge. NET timestamps identify
  // 20 ns intervals rather than absolute time within an interval.
  always @(posedge tx) if(!rst) begin
    if(dut.mii_tx.underrun || dut.core.tx_path.store.mute)
      $fatal(1,"invalid TX");
    if(dut.mii_tx.sfd) begin
      if(nib!=15) $fatal(1,"unexpected SFD marker");
      sfd=elapsed;
    end
  end

  // Print complete frames including preamble and FCS for the independent
  // Python checker. The SFD instant is sampled in 50 MHz clock periods.
  always @(negedge tx) if(!rst) begin
    if(tx_en) begin
      if(nib>=256) $fatal(1,"oversized frame");
      if(nib[0]) bytes[nib/2][7:4]=txd;
      else bytes[nib/2][3:0]=txd;
      if(nib==15 && (txd!==4'hd || sfd+1!=elapsed))
        $fatal(1,"missing SFD");
      nib=nib+1;
    end else if(nib>0) begin
      if(nib[0] || nib<144) $fatal(1,"short/odd frame");
      $write("FRAME %0d ",sfd);
      for(i=0;i<nib/2;i=i+1) $write("%02x",bytes[i]);
      $display("");
      if(bytes[28]===8'd58 && bytes[62]===8'd135) begin
        ns=ns+1;

        if(ns>focus+1) $fatal(1,"unexpected NS");
      end else if(bytes[28]===8'd17) begin
        if(seen==0) $fatal(1,"poll before advertisement");
        udp=udp+1;
      end else $fatal(1,"unrelated output frame");
      nib=0;
    end
  end

  task send_na;
    integer j;
    begin
      $display("INPUT %0d %0d",elapsed,stopped);

      repeat(16) @(negedge rx);
      for(j=0;j<98;j=j+1) begin
        @(negedge rx); symbol={1'b1,na[j][3:0]};
        @(negedge rx); symbol={1'b1,na[j][7:4]};
      end
      @(negedge rx); symbol=0;
      repeat(360) @(negedge net);
      if(seen+retries!=sent) $fatal(1,"NA not accepted");
    end
  endtask

  always @(posedge net) if(!rst) begin
    elapsed<=elapsed+1;
    if(elapsed%SECOND64==0) $fflush();
    if(dut.core.clock.inc!==96'h2af31dc461 || dut.core.client.poll_log2!==6)
      $fatal(1,"unexpected rate change");
    if(dut.core.nbr.age_div!==elapsed%SECOND64 || dut.core.client.res_div!==elapsed%DIV)
      $fatal(1,"divider mismatch");
    if(dut.core.icmp6.retry) begin
      retries=retries+1;
      if(retries>extra || opened!=focus-extra) $fatal(1,"unexpected NS retry");
      $display("RETRY %0d",elapsed);
    end
    if(dut.core.client.changed || dut.core.client.lost ||
       dut.core.icmp6.failed || dut.core.client.nd_unreachable || dut.core.nbr.flush)
      $fatal(1,"unexpected step, loss, failure or flush");
    if(dut.core.nbr.fresh0!=previous)
      $display("CACHE %0d %0d %0d",elapsed,dut.core.nbr.fresh0,dut.core.nbr.age0);
    previous<=dut.core.nbr.fresh0;
    if(dut.core.nbr.use0) $display("USE %0d",elapsed);
    if(dut.core.icmp6.learn_go) begin
      seen=seen+1;
      $display("LEARN %0d %0d %0d",elapsed,dut.core.icmp6.in_flight,dut.core.icmp6.na_s);
    end
    if(dut.core.icmp6.in_flight && (dut.core.icmp6.timeout ||
        dut.core.icmp6.attempts!=((sent<=focus && (seen<focus-extra || dut.core.icmp6.learn_go)) ? retries : 0)))
      $fatal(1,"armed before NS confirmation");
    if(dut.core.client.send_v6) begin
      queued=queued+1;
      if(dut.core.client.res_left!==0 || dut.core.client.nh6!==128'hfe800000000000000000000000000001 || dut.core.nbr.fresh0)
        $fatal(1,"wrong next hop or fresh entry");
      $display("QUEUED %0d %0d %0d %0d %0d",elapsed,dut.core.client.ix,
           dut.core.client.now_t,dut.core.client.awaiting_tx,dut.core.icmp6.in_flight);
    end
    if(dut.core.icmp6.resolve_take) begin
      if(dut.core.icmp6.in_flight || dut.core.icmp6.attempts || dut.core.icmp6.waiting)
        $fatal(1,"overlap");
      opened=opened+1;
      $display("OPEN %0d",elapsed);
    end
    if(ns_end) begin
      sent=sent+1;
      admitted=admitted+1;
      if(opened+retries!=sent || sent!=confirmed+1) $fatal(1,"unmatched NS");
      $display("END %0d",elapsed);
    end
    if(dut.core.icmp6.sfd_edge) begin
      confirmed=confirmed+1;
      if(!dut.core.icmp6.in_flight || confirmed!=sent || confirmed!=ns+1 ||
         !tx_en || nib<16 || sfd>=elapsed || dut.core.icmp6.nd_launch!==(confirmed!=focus))
        $fatal(1,"unexpected SFD confirmation");
      $display("CONFIRM %0d %0d",elapsed,dut.core.icmp6.nd_launch);
    end
    if(dut.core.client.req6_valid) begin
      admitted=admitted+1;
      $display("POLL %0d %0d %0d",elapsed,dut.core.client.ix,dut.core.client.now_t);
    end
    if(dut.core.client.confirmed)
      $display("STAMP %0d %0d %0d",elapsed,dut.core.client.t1_slot,dut.core.client.now_t);
  end

`ifdef GUARDED
  // All enabled and disabled slots share this static next hop. The NS
  // may finish learning before its first SFD, but the mask must survive.
  reg missed=0;
  always @(posedge net) if(!rst) begin
    if(dut.core.client.nd_flight!==dut.core.icmp6.in_flight)
      $fatal(1,"in-flight signal mismatch");
    if(dut.core.icmp6.sfd_edge && dut.core.client.nd_held!==4'hf)
      $fatal(1,"incomplete group at SFD return");
    if(!missed && seen==focus-extra && !dut.core.nbr.fresh0 && dut.core.client.fail) begin
      missed=1;
      $display("MISS %0d %0d",elapsed,dut.core.client.now_t);
    end
  end
`endif

  // Reduce the proposed jump to stay strictly before the next event.
  function automatic longint limit(input longint span,input longint delta);
    limit=(delta>0 && delta<span) ? delta : span;
  endfunction

  task advance;
    longint jump;
    begin
      if(elapsed==stop1 || elapsed==resume1 || elapsed==stop2 || elapsed==resume2 ||
         tx_en || nib!=0 || (!stopped && (admitted!=ns+udp ||
           dut.core.client.awaiting_tx!=0 || dut.core.lat.remaining!=0)) ||
         (stopped && dut.core.tx_path.store.depth!=admitted-ns-udp) ||
         dut.core.client.st!=0 || dut.core.client.sc_act || dut.core.icmp6.st!=0)
        settle=40;
      if(settle>0) settle=settle-1;
      else begin
        jump=TICK-(elapsed%TICK);
        jump=limit(jump,DIV-dut.core.client.res_div);
        jump=limit(jump,SECOND64-dut.core.nbr.age_div);
        // tx_period has no effect during these skips: either TX is
        // stopped or the pending mask is empty. Preserve its exact phase.
        jump=limit(jump,stop1-elapsed);
        jump=limit(jump,resume1-elapsed);
        jump=limit(jump,stop2-elapsed);
        jump=limit(jump,resume2-elapsed);
        if(dut.core.icmp6.armed) jump=limit(jump,WAIT-dut.core.icmp6.timeout);
        if(jump>20) begin
          jump=((jump-10)/8)*8;
          #1;
          dut.core.clock.acc=dut.core.clock.acc+(dut.core.clock.inc*jump*2);
          dut.core.client.res_div=dut.core.client.res_div+jump;
          dut.core.nbr.age_div=dut.core.nbr.age_div+jump;
          if(!stopped) dut.core.lat.progress=dut.core.lat.progress+jump/2;
          if(dut.core.icmp6.armed) dut.core.icmp6.timeout=dut.core.icmp6.timeout+jump;
          elapsed=elapsed+jump;
          skipped=skipped+jump;
          settle=56;
        end
      end
      @(negedge net);
    end
  endtask

  initial begin
    if(!$value$plusargs("active=%d",active) || !$value$plusargs("warm=%d",warm) ||
       !$value$plusargs("resume=%d",resume2)) $fatal(1,"missing configuration");
    if(!$value$plusargs("extra=%d",extra)) extra=0;
    if(extra<0 || extra>2 || (extra && !warm)) $fatal(1,"invalid retry count");
    focus=(warm ? 3 : 1)+extra;
    stop1=warm ? 307500000 : 0;
    resume1=warm ? 700000000 : 0;
    stop2=warm ? (70+extra)*SECOND64 : 20;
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
      if(active==2) begin
        force dut.core.up2_en=0;
        force dut.core.up3_en=0;
      end else begin
        force dut.core.up2_en=1;
        force dut.core.up3_en=1;
      end
    end
    repeat(20) @(negedge net);
    rst=0;

    while(ns<focus+1 && elapsed<resume2+12*SECOND64) begin
      if(sent>seen+retries && sent<=focus && ((sent==focus && stopped) ||
         (sent<focus-extra && ns==sent))) send_na();
      advance();
    end
    repeat(150) @(negedge net);
    if(ns!=focus+1 || queued+extra!=ns || opened!=queued || confirmed!=ns || sent!=ns ||
       retries!=extra || seen+extra!=focus || stopped || stops!=1+warm || nib!=0 || tx_en ||
       !dut.core.icmp6.armed || dut.core.icmp6.attempts!=1)
      $fatal(1,"incomplete run");
    $display("SUMMARY %0d %0d %0d %0d",ns,udp,elapsed,skipped);
    $finish;
  end
  initial begin #30000000; $fatal(1,"stalled simulation"); end
endmodule
