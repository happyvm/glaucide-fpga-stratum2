// SPDX-License-Identifier: Apache-2.0
// Local MII clock suspension. No forced ready, frame data, commit or SFD.
`timescale 1ns/1ps
module spacing_tb;
  localparam integer WAIT_NET = 1 << 26;
  localparam integer DIV_NET = 1 << 23;
  reg clk=0, net=0, sync=0, rx=0, ref_tx=0, locked=0, stopped=0;
  wire tx=ref_tx && !stopped;
  wire rst,rst_net,rst_sync,rst_rx,rst_tx,rst_phy,tx_en;
  wire [3:0] txd;
  integer phase,target,hold,active;
  integer ends=0, commits=0, frames=0, retires=0, expired=0, notices=0;
  integer nib=0, markers=0, i, skipped=0, elapsed=0, settle=100;
  reg [7:0] data[0:97];
  reg [63:0] pause_at=0, resume_at=0, launch=0;
  reg done=0, measuring=0;
  integer restart=0;
  function automatic [63:0] ns_now;
    ns_now=$time + 64'd20*skipped;
  endfunction

  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin
    if(!$value$plusargs("phase=%d",phase) || !$value$plusargs("target=%d",target)
       || !$value$plusargs("hold=%d",hold) || !$value$plusargs("active=%d",active))
      $fatal(1,"missing configuration");
    #(phase); forever #20 ref_tx=!ref_tx;
  end
  arty_reset reset_ctrl(.clk_sys(clk),.clk_net(net),.clk_sync(sync),
    .clk_rx(rx),.clk_tx(tx),.locked(locked),.rst_sys(rst),.rst_net(rst_net),
    .rst_sync(rst_sync),.rst_rx(rst_rx),.rst_tx(rst_tx),.rst_phy(rst_phy));
  arty_top dut(.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst_net),.rst_sync(rst_sync),.rst_rx(rst_rx),
    .rst_tx(rst_tx),.rst_phy(rst_phy),.rxd(4'd0),.rx_dv(1'b0),
    .rx_er(1'b0),.mdio_i(1'b1),.txd(txd),.tx_en(tx_en));

  // Stop low for exactly 'hold' complete 40 ns TX periods immediately
  // after the selected ICMPv6 final transfer, before that frame's commit.
  always @(negedge ref_tx) if(measuring && !rst_net && !rst_tx) begin
    if(!stopped && target>0 && ends==target && !done) begin
      if(tx_en || nib!=0 || commits!=frames || commits!=target-1)
        $fatal(1,"pause did not precede the target commit");
      stopped<=1;
      pause_at=ns_now();
      resume_at=pause_at+64'd40*hold;
      $display("PAUSE %0d",pause_at);
    end else if(stopped && ns_now()>=resume_at) begin
      if(ns_now()!=resume_at || tx_en || frames!=target-1)
        $fatal(1,"incorrect pause length or unexpected TX");
      stopped<=0;
      done=1;
      $display("RESUME %0d %0d %0d",resume_at,dut.core.tx_path.store.depth,
               dut.core.tx_path.store.cptr-dut.core.tx_path.store.rptr);
    end
  end

  always @(posedge net) if(measuring && !rst_net) begin
    elapsed<=elapsed+1;
    if(pause_at!=0 && (rst || rst_sync || rst_rx || rst_tx || !locked))
      $fatal(1,"reset or lock lost");
    if(dut.core.icmp6.send_end && dut.core.icmp6.solicitation) begin
      ends=ends+1;
      if(ends>3) $fatal(1,"unexpected solicitation");
      $display("END %0d",ns_now());
    end
    if(dut.core.icmp6.in_flight && (dut.core.icmp6.timeout!==0 || dut.core.icmp6.due))
      $fatal(1,"timer ran before SFD confirmation");
    if(dut.core.icmp6.sfd_edge && !dut.core.icmp6.nd_launch)
      $fatal(1,"orphan confirmation after startup");
    if(dut.core.icmp6.nd_launch) begin
      if(markers!=ends || frames!=ends-1 || dut.core.icmp6.attempts!=ends-1)
        $fatal(1,"confirmation outside its frame");
      $display("CONFIRM %0d",ns_now());
    end
    if(dut.core.icmp6.retry) $display("RETRY %0d",ns_now());
    if(dut.core.icmp6.exhausted) begin
      expired=expired+1;
      $display("TIMEOUT %0d",ns_now());
    end
    if(|dut.core.client.nd_unreachable) begin
      notices=notices+1;
      $display("NOTICE %0d %0d",ns_now(),dut.core.client.nd_unreachable);
    end
  end

  always @(posedge clk) if(measuring && !rst) begin
    if(dut.core.tx_path.store.commit) begin
      commits=commits+1;
      if(commits>ends || dut.core.tx_path.store.ntp_reply)
        $fatal(1,"unexpected commit");
      $display("COMMIT %0d",ns_now());
    end
    if(dut.core.tx_path.store.retire) begin
      if(dut.core.tx_path.store.bad_e) $fatal(1,"unsuccessful retirement");
      retires=retires+1;
    end
  end

  always @(posedge tx) if(measuring && !rst_tx) begin
    if(dut.mii_tx.underrun || dut.core.tx_path.store.mute)
      $fatal(1,"invalid TX");
    if(dut.mii_tx.sfd) begin
      markers=markers+1;
      $display("MARK %0d",ns_now());
    end
  end

  // Sample stable nibbles on the falling edge. The registered pins
  // launched the high nibble of D5 at the preceding rising edge.
  always @(negedge tx) if(measuring && !rst_tx) begin
    if(tx_en===1'b1) begin
      if(nib>=196 || ^txd===1'bx) $fatal(1,"invalid nibble");
      if(nib[0]) data[nib/2][7:4]=txd;
      else data[nib/2][3:0]=txd;
      if(nib==15) begin
        if(txd!==4'hd || markers!=frames+1) $fatal(1,"missing SFD");
        launch=ns_now()-20;
      end
      nib=nib+1;
    end else if(tx_en!==1'b0) $fatal(1,"unknown enable");
    else if(nib!=0) begin
      if(nib!=196 || frames>=commits) $fatal(1,"incomplete or unexpected NS");
      $write("FRAME %0d ",launch);
      for(i=0;i<98;i=i+1) $write("%02x",data[i]);
      $display("");
      frames=frames+1;
      nib=0;
    end
  end

  // The TX clock phase is preserved by skipping an even number of NET
  // periods. Only skip stable waits, including committed words held in
  // the store with TX stopped. Stop before a deadline or resumption.
  task advance;
    integer jump;
    reg [63:0] remaining;
    begin
      if(ends!=commits || nib!=0 || tx_en || (!stopped && retires!=commits)
         || (!dut.core.icmp6.armed && !stopped)) settle=96;
      if(settle>0) settle=settle-1;
      else begin
        jump=WAIT_NET-dut.core.icmp6.timeout;
        if(DIV_NET-dut.core.client.res_div<jump) jump=DIV_NET-dut.core.client.res_div;
        // Don't skip any scheduler tick (1/64 s). Allow the scan and
        // cache lookups to settle in each interval.
        if(781250-(elapsed%781250)<jump) jump=781250-(elapsed%781250);
        if(stopped) begin
          remaining=(resume_at-ns_now())/20;
          if(remaining<jump) jump=remaining;
        end
        if(jump>8) begin
          jump=(jump-6)&32'h7ffffffe;
          #1;
          dut.core.clock.acc=dut.core.clock.acc+(dut.core.clock.inc*jump*2);
          dut.core.client.res_div=dut.core.client.res_div+jump;
          if(dut.core.icmp6.armed) dut.core.icmp6.timeout=dut.core.icmp6.timeout+jump;
          elapsed=elapsed+jump;
          skipped=skipped+jump;
          settle=64;
        end
      end
      @(negedge net);
    end
  endtask

  initial begin
    #1;
    force dut.core.up0_addr=128'h20010db8009900000000000000000001;
    force dut.core.up1_addr=128'h20010db8009900000000000000000002;
    force dut.core.up2_addr=128'h20010db8009900000000000000000003;
    force dut.core.up3_addr=128'h20010db8009900000000000000000004;
    force dut.core.up0_v6=1; force dut.core.up1_v6=1;
    force dut.core.up2_v6=1; force dut.core.up3_v6=1;
    force dut.core.up0_en=1;
    if(active==1) begin
      force dut.core.up1_en=0; force dut.core.up2_en=0; force dut.core.up3_en=0;
    end else begin
      force dut.core.up1_en=1; force dut.core.up2_en=1; force dut.core.up3_en=1;
    end
    #200; locked=1;
    wait(rst_net===1'b0);
    // Optional prior epoch. Force only the clock/lock inputs. Drop lock
    // either before launch or with the return toggle high, then hold TX
    // low beyond the common startup barrier.
    if($value$plusargs("restart=%d",restart) && restart!=0) begin
      if(restart==1) begin
        wait(dut.core.icmp6.in_flight===1'b1);
        @(negedge ref_tx); stopped<=1;
        wait(dut.core.tx_path.store.depth==1);
        if(dut.core.icmp6.armed || tx_en || dut.core.tx_path.store.nd_toggle)
          $fatal(1,"bad pre-launch reset point");
      end else begin
        // Sample only settled NET state after the parallel register updates.
        @(negedge net);
        while(dut.core.icmp6.armed!==1'b1) @(negedge net);
        @(negedge ref_tx); stopped<=1;
        if(!dut.core.tx_path.store.nd_toggle || dut.core.icmp6.attempts!=1)
          $fatal(1,"bad post-launch reset point");
      end
      #2; locked=0;
      #400; locked=1;
      #2400;
      if(rst!==1 || rst_net!==1 || dut.core.icmp6.in_flight!==0 ||
         dut.core.icmp6.waiting!==0 || dut.core.icmp6.attempts!==0 ||
         dut.core.icmp6.timeout!==0 || dut.core.tx_path.store.nd_toggle!==0 ||
         dut.core.icmp6.sfd_seen!==0 || dut.core.tx_path.store.depth!==0)
        $fatal(1,"old NS state survived or barrier released before TX returned");
      @(negedge ref_tx); stopped<=0;
      wait(rst_net===1'b0);
      $display("RESTART %0d",restart);
    end
    measuring=1;
    while((retires<3 || !expired) && elapsed<480000000) advance();
    repeat(200) @(negedge net);
    if(ends!=3 || commits!=3 || markers!=3 || frames!=3 || retires!=3
       || expired!=1 || notices!=1 || nib!=0 || tx_en || stopped
       || (target!=0 && !done) || dut.core.tx_path.store.depth!==0)
      $fatal(1,"unbalanced trace");
    $display("FINISH %0d %0d",elapsed,skipped);
    $finish;
  end
  initial begin #10000000; $fatal(1,"stalled simulation"); end
endmodule
