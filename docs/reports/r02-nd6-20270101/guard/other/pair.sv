// SPDX-License-Identifier: Apache-2.0
// Local MII validation, based on ../../independent/pair.sv.
// The only time skips are in the testbench at falling NET edges.
`timescale 1ns/1ps
module nd6_tb;
  localparam integer TICK=781250, DIV=8388608;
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
  localparam integer STOP=20;
  longint elapsed=0,skipped=0,resume;
  integer settle=100,sent=0,opened=0,queued=0,confirmed=0,seen=0;
  integer ns=0,udp=0,admitted=0,nib=0,i;
  longint sfd=0;
  reg [7:0] na[0:97], bytes[0:127];
  wire [3:0] held=dut.core.client.nd_held;
  wire [3:0] active=dut.core.client.nd_active;
  wire [3:0] a=dut.core.client.res0, b=dut.core.client.res1;
  localparam [127:0] ROUTER=128'hfe800000000000000000000000000001;
  localparam [127:0] DIRECT=128'hfe800000000000000000000000000042;
  reg previous=0;
  wire ns_end=dut.core.icmp6.send_end && dut.core.icmp6.solicitation;

  always @(negedge ref_tx) if(!rst) begin
    if(elapsed==STOP) begin
      if(stopped || tx_en || nib!=0 || dut.core.tx_path.store.depth!=0)
        $fatal(1,"stop outside idle TX");
      stopped<=1;
      $display("STOP %0d",elapsed);
    end
    if(elapsed==resume) begin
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
        if(ns>2) $fatal(1,"unexpected NS");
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
      if(seen!=sent) $fatal(1,"NA not accepted");
    end
  endtask

  always @(posedge net) if(!rst) begin
    elapsed<=elapsed+1;
    if(elapsed%SECOND64==0) $fflush();
    if(dut.core.clock.inc!==96'h2af31dc461 || dut.core.client.poll_log2!==6)
      $fatal(1,"unexpected rate change");
    if(dut.core.nbr.age_div!==elapsed%SECOND64 || dut.core.client.res_div!==elapsed%DIV)
      $fatal(1,"divider mismatch");
    if(dut.core.client.changed || dut.core.client.lost || dut.core.icmp6.retry ||
       dut.core.icmp6.failed || dut.core.client.nd_unreachable || dut.core.nbr.flush)
      $fatal(1,"unexpected step, loss, NS retry, failure or flush");
    if(dut.core.nbr.fresh0!=previous)
      $display("CACHE %0d %0d %0d",elapsed,dut.core.nbr.fresh0,dut.core.nbr.age0);
    previous<=dut.core.nbr.fresh0;
    if(dut.core.nbr.use0) $display("USE %0d",elapsed);
    if(dut.core.icmp6.learn_go) begin
      seen=seen+1;
      $display("LEARN %0d %0d %0d",elapsed,dut.core.icmp6.in_flight,dut.core.icmp6.na_s);
    end
    if(dut.core.icmp6.in_flight && (dut.core.icmp6.attempts || dut.core.icmp6.timeout))
      $fatal(1,"armed before NS confirmation");
    if(dut.core.client.send_v6) begin
      queued=queued+1;
      if(dut.core.client.res_left!==0 || dut.core.client.nh6!==(queued==1 ? ROUTER : DIRECT))
        $fatal(1,"wrong next hop or nonzero guard");
      $display("HELD %0d %0d %0d %0d %0d",elapsed,active,held,a,b);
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
      if(opened!=sent || sent!=confirmed+1) $fatal(1,"not an independent command");
      $display("END %0d",elapsed);
    end
    if(dut.core.icmp6.sfd_edge) begin
      confirmed=confirmed+1;
      if(!dut.core.icmp6.in_flight || confirmed!=sent || confirmed!=ns+1 ||
         !tx_en || nib<16 || sfd>=elapsed || dut.core.icmp6.nd_launch!==(confirmed==2))
        $fatal(1,"unexpected SFD confirmation");
      $display("HELD %0d %0d %0d %0d %0d",elapsed,active,held,a,b);
      $display("CONFIRM %0d %0d",elapsed,dut.core.icmp6.nd_launch);
    end
    if(dut.core.client.req6_valid) begin
      admitted=admitted+1;
      $display("POLL %0d %0d %0d",elapsed,dut.core.client.ix,dut.core.client.now_t);
    end
    if(dut.core.client.confirmed)
      $display("STAMP %0d %0d %0d",elapsed,dut.core.client.t1_slot,dut.core.client.now_t);
  end

  // Predict the held mask from the two ordered NS transfers alone. In
  // particular, nd_active can refer to B long before A's SFD returns.
  reg [3:0] flight=0, mask=0, count_a=0, count_b=0;
  reg second=0;
  always @(posedge net) if(!rst) begin
    if(dut.core.client.nd_flight!==(flight!=0) ||
       dut.core.icmp6.in_flight!==(flight!=0) || held!==mask ||
       a!==count_a || b!==count_b ||
       dut.core.client.res2!==0 || dut.core.client.res3!==0)
      $fatal(1,"guard mismatch at %0d",elapsed);
    if(elapsed!=0 && elapsed%DIV==0)
      $display("TICK %0d %0d %0d %0d",elapsed,held,a,b);
    if(ns_end) begin
      flight<=second ? 2 : 1;
      second<=1;
    end else if(dut.core.icmp6.sfd_edge) flight<=0;
    mask<=flight;
    if(mask[0] || (dut.core.client.send_v6 && dut.core.client.ix==0)) count_a<=8;
    else if(count_a!=0 && (elapsed+1)%DIV==0) count_a<=count_a-1;
    if(mask[1] || (dut.core.client.send_v6 && dut.core.client.ix==1)) count_b<=8;
    else if(count_b!=0 && (elapsed+1)%DIV==0) count_b<=count_b-1;
  end

  // Reduce the proposed jump to stay strictly before the next event.
  function automatic longint limit(input longint span,input longint delta);
    limit=(delta>0 && delta<span) ? delta : span;
  endfunction

  task advance;
    longint jump;
    begin
      if(!stopped || elapsed==resume || tx_en || nib!=0 ||
         dut.core.tx_path.store.depth!=admitted ||
         dut.core.client.st!=0 || dut.core.client.sc_act || dut.core.icmp6.st!=0)
        settle=40;
      if(settle>0) settle=settle-1;
      else begin
        jump=TICK-(elapsed%TICK);
        jump=limit(jump,DIV-dut.core.client.res_div);
        jump=limit(jump,SECOND64-dut.core.nbr.age_div);
        // TX remains stopped throughout each skip.
        jump=limit(jump,resume-elapsed);
        if(jump>20) begin
          jump=((jump-10)/8)*8;
          #1;
          dut.core.clock.acc=dut.core.clock.acc+(dut.core.clock.inc*jump*2);
          dut.core.client.res_div=dut.core.client.res_div+jump;
          dut.core.nbr.age_div=dut.core.nbr.age_div+jump;
          elapsed=elapsed+jump;
          skipped=skipped+jump;
          settle=56;
        end
      end
      @(negedge net);
    end
  endtask

  initial begin
    if(!$value$plusargs("resume=%d",resume)) $fatal(1,"missing configuration");
    $readmemh("na.hex",na);
    force dut.core.up0_addr=128'h20010db8009900000000000000000001;
    force dut.core.up1_addr=DIRECT;
    force dut.core.up2_addr=128'hfe800000000000000000000000000043;
    force dut.core.up3_addr=128'hfe800000000000000000000000000044;
    force dut.core.up0_v6=1;
    force dut.core.up1_v6=1;
    force dut.core.up2_v6=1;
    force dut.core.up3_v6=1;
    force dut.core.up0_en=1;
    force dut.core.up1_en=1;
    force dut.core.up2_en=0;
    force dut.core.up3_en=0;
    repeat(20) @(negedge net);
    rst=0;
    while(ns<2 && elapsed<resume+10000) begin
      if(sent==1 && seen==0 && stopped) send_na();
      advance();
    end
    repeat(150) @(negedge net);
    if(ns!=2 || queued!=ns || opened!=ns || confirmed!=ns || sent!=ns ||
       seen!=1 || stopped || nib!=0 || tx_en || udp!=1 ||
       !dut.core.icmp6.armed || dut.core.icmp6.attempts!=1)
      $fatal(1,"incomplete run");
    $display("SUMMARY %0d %0d %0d %0d",ns,udp,elapsed,skipped);
    $finish;
  end
  initial begin #30000000; $fatal(1,"stalled simulation"); end
endmodule
