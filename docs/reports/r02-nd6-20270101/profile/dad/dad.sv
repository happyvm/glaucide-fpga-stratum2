// SPDX-License-Identifier: Apache-2.0
// Local MII only, unchanged top and reset. All clock edges are simulated.
`timescale 1ns/1ps
module dad_tb;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  reg [4:0] symbol=0, stimulus[0:16383];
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

  integer start_ns,words,idx,n=0,i,sfd=0,frames=0;
  reg [7:0] bytes[0:127];
  initial begin
    if(!$value$plusargs("words=%d",words) || words<=0 || words>16384)
      $fatal(1,"invalid RX length");
    $readmemh("mii.hex",stimulus,0,words-1);
    repeat(20) @(negedge net);
    start_ns=$time;
    rst=0;
    for(idx=0;idx<words;idx=idx+1) begin
      @(negedge rx);
      if(stimulus[idx][4] && !symbol[4]) $display("RX %0d",$time+20-start_ns);
      symbol=stimulus[idx];
    end
    @(negedge rx);
    if(symbol!=0 || n!=0 || tx_en || dut.core.tx_path.store.depth!=0)
      $fatal(1,"incomplete MII transaction");
    $display("END %0d %0d",$time-start_ns,frames);
    $finish;
  end

  always @(posedge net) if(!rst) begin
    if(dut.core.icmp6.start_ns!==0 || dut.core.icmp6.learn_go!==0 ||
       dut.core.icmp6.in_flight!==0 || dut.core.client.send_v6!==0)
      $fatal(1,"unexpected local resolution or learning");
    if(dut.core.icmp6.ns_reply) begin
      if(dut.core.icmp6.unspecified!==1 || dut.core.icmp6.dad_ok!==1)
        $fatal(1,"expected a DAD probe");
      $display("DAD %0d",$time-start_ns);
    end
  end

  // Timestamp the launch of the high nibble of D5, then read the
  // stable MII nibble on the falling edge.
  always @(posedge tx) if(!rst) begin
    if(dut.mii_tx.underrun || dut.core.tx_path.store.mute)
      $fatal(1,"invalid TX");
    if(dut.mii_tx.sfd) begin
      if(n!=15) $fatal(1,"bad SFD phase");
      sfd=$time-start_ns;
    end
  end
  always @(negedge tx) if(!rst) begin
    if(tx_en) begin
      if(n>=256) $fatal(1,"unexpected large frame");
      if(n==15 && (txd!==4'hd || $time-start_ns!=sfd+20))
        $fatal(1,"bad SFD");
      if(n[0]) bytes[n/2][7:4]=txd;
      else bytes[n/2][3:0]=txd;
      n=n+1;
    end else if(n>0) begin
      if(n[0] || n<144) $fatal(1,"short/odd frame");
      $write("FRAME %0d ",sfd);
      for(i=0;i<n/2;i=i+1) $write("%02x",bytes[i]);
      $display("");
      n=0;
      frames=frames+1;
    end
  end
endmodule
