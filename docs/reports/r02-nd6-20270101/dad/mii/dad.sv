// SPDX-License-Identifier: Apache-2.0
// Local MII and MDIO pins only. Accelerate idle counts, never grant an address.
`timescale 1ns/1ps
module dad_tb;
  localparam integer WAIT_NET = 1 << 26;
  reg clk=0,net=0,sync=0,rx=0,osc=0,rst=1,hold_tx=0;
  wire tx=osc && !hold_tx;
  reg [4:0] symbol=0;
  reg [7:0] feed[0:65535];
  wire tx_en,link_up,id_ok,ready;
  wire [3:0] txd;
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin #7; forever #20 osc=!osc; end

  // Model the two identifier words and BMSR.link on the MDIO input.
  wire [15:0] mdio_word = dut.phy.step==0 ? 16'h2000 :
                          dut.phy.step==1 ? 16'h5c90 : 16'h0004;
  wire mdio_in = dut.phy.bitn>=48 ? mdio_word[15-dut.phy.bitn[3:0]] : dut.phy.bitn!=47;
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(mdio_in),
    .phy_rstn(),.mdc(),.mdio_o(),.mdio_oe(),
    .link_up(link_up),.id_ok(id_ok),.phy_ready(ready),.tx_en(tx_en),.txd(txd));

  integer stage=-1,words,margin,nib=0;
  longint skipped=0,started=0,sfd=0,ended=0;
  reg [7:0] bytes[0:127];
  wire [1:0] active = dut.core.icmp6.dad_status;
  wire [1:0] conflict = {dut.core.icmp6.dad_gua_conflict,dut.core.icmp6.dad_ll_conflict};
  reg [1:0] last_active=0;

  // Account for skipped DAD cycles only. The PHY reset, post-reset
  // and BMSR polling delays are shortened, not included in this clock.
  function automatic longint stamp();
    stamp=$time-started+20*skipped;
  endfunction

  task automatic bring_up;
    if (link_up || dut.phy.phase!=0 || nib!=0 || tx_en) $fatal(1,"boot");
    @(negedge clk);
    dut.phy.tmr=25'd999900;
    wait (dut.phy.phase==1);
    @(negedge clk);
    dut.phy.tmr=25'd19999900;
    wait (dut.phy.in_pause && ready);
    @(negedge clk);
    dut.phy.tmr=25'd9999900;
    wait (link_up);
    if (!id_ok || !ready) $fatal(1,"MDIO");
    $display("LINK %0d",stamp());
  endtask

  task automatic advance_timeout;
    integer amount;
    @(negedge net);
    if (!link_up || hold_tx || nib!=0 || tx_en || symbol!=0 ||
        dut.core.tx_path.store.depth!=0 || dut.core.icmp6.in_flight ||
        dut.core.icmp6.st!=0 || !dut.core.icmp6.dad_waiting || dut.core.icmp6.timeout==0)
      $fatal(1,"not an idle response interval");
    amount=(WAIT_NET-margin-dut.core.icmp6.timeout) & ~1;
    if(amount<=0) $fatal(1,"late skip");
    $display("SKIP %0d %0d %0d",stamp(),dut.core.icmp6.timeout,amount);
    dut.core.icmp6.timeout=dut.core.icmp6.timeout+amount;
    skipped=skipped+longint'(amount);
  endtask

  initial begin
    if(!$value$plusargs("words=%d",words) || words<=0 || words>65536 ||
       !$value$plusargs("margin=%d",margin) || margin<16 || margin>512)
      $fatal(1,"invalid command count or margin");
    $readmemh("mii.hex",feed,0,words-1);
    repeat (20) @(negedge net);
    started=$time;
    rst=0;
    for(integer i=0;i<words;i=i+1) begin
      @(negedge rx);
      case (feed[i])
        8'h40: begin
          if(symbol!=0 || nib!=0 || tx_en) $fatal(1,"incomplete stage");
          stage=stage+1;
          $display("STEP %0d %0d %0d",stage,stamp(),active);
        end
        8'h41: bring_up();
        8'h42: advance_timeout();
        8'h43,8'h44: begin
          @(negedge osc);
          if(nib!=0 || tx_en || hold_tx!=(feed[i]==8'h44)) $fatal(1,"pause");
          if(hold_tx && !dut.core.icmp6.in_flight) $fatal(1,"missing NS before resume");
          hold_tx=!hold_tx;
          $display("HOLD %0d %0d",stamp(),hold_tx);
        end
        default: begin
          if(feed[i]>31) $fatal(1,"unknown command");
          if(feed[i][4] && !symbol[4]) $display("RX %0d %0d",stage,stamp()+20);
          symbol=feed[i][4:0];
        end
      endcase
    end
    @(negedge rx);
    if (symbol!=0 || nib!=0 || tx_en || hold_tx || dut.core.tx_path.store.depth!=0 ||
        dut.core.icmp6.in_flight || dut.core.icmp6.dad_waiting || !link_up)
      $fatal(1,"incomplete finish");
    $display("END %0d %0d %0d %0d",stamp(),active,conflict,skipped);
    $finish;
  end
  initial begin #5000000; $fatal(1,"watchdog"); end

  always @(posedge net) if(!rst) begin
    if (dut.core.icmp6.learn_go || dut.core.client.send_v6)
      $fatal(1,"unexpected resolution with four IPv4 peers");
    if (hold_tx && (active!=0 || dut.core.icmp6.timeout!=0)) $fatal(1,"early timer");
    if (dut.core.icmp6.dad_finish)
      $display("FINISH %0d %0d %0d",stage,stamp(),conflict);
    if (dut.core.icmp6.sfd_edge) begin
      if(!dut.core.icmp6.in_flight || !tx_en || nib<16) $fatal(1,"SFD return");
      $display("ACK %0d %0d",stage,stamp());
    end
    if(active!=last_active) begin
      $display("ACTIVE %0d %0d %0d",stage,stamp(),active);
      last_active=active;
    end
  end

  always @(posedge tx) if(!rst) begin
    if(dut.mii_tx.underrun || dut.core.tx_path.store.mute) $fatal(1,"invalid TX");
    if(dut.mii_tx.sfd) begin
      if(nib!=15) $fatal(1,"bad SFD phase");
      sfd=stamp();
    end
  end
  always @(negedge tx) if(!rst) begin
    if(tx_en) begin
      if(nib==0 && ended!=0 && stamp()-ended<960) $fatal(1,"IFG");
      if(nib>=256) $fatal(1,"oversize");
      if(nib==15 && (txd!=4'hd || stamp()!=sfd+20)) $fatal(1,"SFD");
      if(nib[0]) bytes[nib/2][7:4]=txd;
      else bytes[nib/2][3:0]=txd;
      nib=nib+1;
    end else if(nib!=0) begin
      if(nib[0] || nib<144) $fatal(1,"short/odd frame");
      $write("FRAME %0d %0d ",stage,sfd);
      for(integer j=0;j<nib/2;j=j+1) $write("%02x",bytes[j]);
      $display("");
      nib=0;
      ended=stamp();
    end
  end
endmodule
