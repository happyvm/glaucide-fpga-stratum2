// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module route_top_tb;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  reg [4:0] symbol=0;
  wire tx_en;
  wire [3:0] txd;
  integer periods, phase, delay_tx, due, words, i, tail;
  reg [4:0] feed [0:2097151];
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin
    if (!$value$plusargs("phase=%d",phase) || !$value$plusargs("delay=%d",delay_tx))
      $fatal(1,"TX clocks");
    #(phase);
    repeat(12) #20 tx=!tx;
    if (delay_tx>0) #(delay_tx);
    $display("RESUME %0d",$time);
    if ($value$plusargs("periods=%d",periods)) begin
      repeat(periods) begin
        repeat(336) #20 tx=!tx;
        #320960;
      end
      $display("CONTINUOUS %0d",$time);
    end
    forever #20 tx=!tx;
  end
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1),
    .txd(txd),.tx_en(tx_en));
  wire [4:0] grants={dut.core.arp_grant,dut.core.control6,dut.core.control4,
                      |dut.core.poll6,|dut.core.poll4};
  wire [6:0] pending=dut.core.route.pending;
  wire want=dut.core.route.want, take=dut.core.route.take;
  wire reserve=dut.core.reserve, done=dut.core.finished;
  wire full=dut.core.tx_path.store.full;
  reg waiting=0;
  integer n=0,credit=0,full_net=0,ntp=0,starts=0;
  integer words_out=0,segment=0,rx_start=0;
  reg [4:0] combined=0;
  integer arp_in=0, arp_used=0, tx_bursts=0;
  reg prev_en=0;
  always @(negedge tx) if (!rst) begin
    if (tx_en && !prev_en) tx_bursts=tx_bursts+1;
    prev_en=tx_en;
  end
  always @(posedge rx) if (!rst && dut.rsfd) rx_start=rx_start+1;
  always @(posedge net) if (!rst) begin
    if (dut.core.ef_tx_valid && dut.core.ef_tx_ready) begin
      segment=segment+1;
      words_out=words_out+1;
      if (done) begin
        if (segment>380) $fatal(1,"long FCS");
        $display("LENGTH %0d %0d",n,segment);
        segment=0;
      end
    end
    if (want && !reserve) $display("STATE %0d %0d %0d %0d %0d",n,words_out,segment,dut.core.tx_path.store.used,dut.core.tx_path.store.depth);
    if (dut.core.unreachable6.send_m) $display("ERROR6 %0d",n);
    combined=combined|grants;
    if (dut.core.arp.send_rep) arp_in=arp_in+1;
    if (dut.core.arp_grant) arp_used=arp_used+1;
    if (want && !reserve && !take)
      $display("EDGE %0d %0d %0d %0d %0d %0d",n,dut.core.h0_rx_valid,dut.core.h0_rx_ready,
               dut.core.route.drain,dut.core.route.hold,dut.core.arp.send_rep);
    if (pending!=credit || pending>27 || (reserve && grants!=0) || grants[1])
      $fatal(1,"credit or mask");
    if (waiting && !want) $fatal(1,"lost eligibility");
    if (take && (pending!=0 || grants!=0)) $fatal(1,"early route");
    if (full) full_net=full_net+1;
    if (want && !waiting) begin
      $display("W %0d %0d %0d %0d %0d",n,pending,reserve,full,dut.core.tx_path.store.used);
      starts=starts+1;
    end
    if (want && !reserve) $display("OPEN %0d %0d %0d",n,pending,grants);
    if (take) begin
      $display("TAKE %0d",n);
      ntp=ntp+1;
    end
    waiting=want && !take;
    if (waiting && dut.core.route.drain==1)
      $display("LAST %0d %0d %0d",n,pending,done);
    if (grants!=0 || done || take) $display("FLOW %0d %0d %0d %0d %0d %0d",n,pending,grants,done,take,reserve);
    credit=credit+$countones(grants)+take-done;
    n=n+1;
  end
  always @(posedge tx) if (!rst && dut.und) $fatal(1,"TX underrun");
  always @(posedge clk) if (!rst && dut.core.tx_path.store.commit)
    $display("COMMIT %0d",$time);
  // Optional single timer expiry. No driving of grants, channels or reservation.
  initial if ($value$plusargs("due=%d",due) && due>=0) begin
    @(negedge rst);
    repeat(due) @(negedge net);
    dut.core.client.m_tm[1][95:64]=dut.core.client.now_t-32'd16;
    $display("TIMER %0d",n);
  end
  initial begin
    if (!$value$plusargs("words=%d",words) || words>2097152 || !$value$plusargs("tail=%d",tail)) $fatal(1,"input");
    $readmemh("mii.hex",feed,0,words-1);
    repeat(12) @(negedge rx);
    rst=0;
    repeat(50) @(negedge rx);
    for(i=0;i<words;i=i+1) begin
      symbol=feed[i];
      @(negedge rx);
    end
    symbol=0;
    repeat(tail) @(negedge rx);
    $display("SOURCE %0d %0d %0d",arp_in,arp_used,tx_bursts);
    $display("TOTAL %0d %0d %0d",words_out,combined,rx_start);
    $display("END %0d %0d %0d %0d %0d %0d",n,full_net,starts,ntp,pending,waiting);
    if (waiting || pending!=0 || starts!=ntp || dut.core.tx_path.store.used!=0 || tx_en)
      $fatal(1,"not drained");
    $finish;
  end
endmodule
