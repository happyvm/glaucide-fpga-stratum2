// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module resume_tb;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  reg [4:0] symbol=0;
  wire tx_en;
  wire [3:0] txd;
  integer phase, due, words, i, tail, stop_at, duration, step_at, sign;
  reg [4:0] feed [0:65535];
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin
    if (!$value$plusargs("phase=%d",phase) || !$value$plusargs("stop=%d",stop_at)
        || !$value$plusargs("duration=%d",duration)) $fatal(1,"TX clocks");
    #(phase);
    forever begin
      #20;
      tx=!tx;
      if (!tx && $time==stop_at) begin
        $display("PAUSE %0d",$time);
        #(duration);
        $display("RESUME %0d",$time);
      end
    end
  end
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1),
    .txd(txd),.tx_en(tx_en));
  initial if ($value$plusargs("step=%d",step_at) && step_at>0) begin
    if (!$value$plusargs("sign=%d",sign)) $fatal(1,"step");
    #(step_at-4);
    if (clk || rst || dut.core.step_en) $fatal(1,"phase");
    if (sign<0) force dut.core.step=96'hffffffff0000000000000000;
    else force dut.core.step=96'h000000010000000000000000;
    force dut.core.step_en=1;
    #10;
    release dut.core.step_en;
    release dut.core.step;
  end
  initial if ($value$plusargs("due=%d",due) && due>=0) begin
    @(negedge rst);
    repeat(due) @(negedge net);
    dut.core.client.m_tm[1][95:64]=dut.core.client.now_t-32'd16;
    $display("TIMER %0d",$time);
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.route.take) $display("ADMIT %0d %b",$time,dut.core.synced);
    if (dut.core.rp_rx_valid && dut.core.rp_rx_ready && dut.core.rp_rx_data[1])
      $display("LAST %0d %b",$time,dut.core.rp_rx_data[0]);
    if (dut.core.poll4!=0) $display("POLL %0d",$time);
    if (dut.core.finished) $display("FIN %0d",$time);
    if (dut.core.net_st_rx_valid && dut.core.net_st_rx_ready)
      $display("NET %0d %h",$time,dut.core.net_st_rx_data);
  end
  reg active_rx=0;
  always @(posedge rx) if (!rst) begin
    if (!active_rx && symbol[4]) $display("RX %0d",$time+600);
    active_rx<=symbol[4];
    if (dut.core.rx_path.data.full) $fatal(1,"RX full");
  end
`define Q dut.core.tx_path.store
  integer blocked=0;
  always @(posedge clk) if (!rst) begin
    if (`Q.full) blocked<=blocked+1;
    if (dut.core.step_en) $display("STEP %0d %h",$time,dut.core.step);
    if (dut.core.stepped) $display("EPOCH %0d %h",$time,dut.core.clock.acc);
    if (`Q.take) $display("INPUT %0d %h",$time,`Q.frames_data);
    if (`Q.commit) $display("COMMIT %0d %h %d",$time,`Q.cookie_data,`Q.cookie_wr);
    if (`Q.rewind) $display("REWIND %0d",$time);
    if (`Q.sfd_e) $display("CAP %0d %h %h %b %b %b",$time,`Q.capv,`Q.target_head,`Q.outside,`Q.pending,`Q.reject_w);
    if (`Q.ok_e || `Q.bad_e)
      $display("RET %0d %h %h %d %b",$time,`Q.cookie_head,`Q.cap,`Q.cookie_rd,`Q.ok_e);
    if (`Q.send) $display("SEND %0d %h",$time,`Q.stamps_data);
  end
  integer tick=0;
  always @(posedge tx) if (!rst) begin
    tick<=tick+1;
    if (dut.und) $fatal(1,"underrun");
    if (dut.mii_tx.start) $display("START %0d %d",$time,tick);
    if (dut.tsfd) $display("SFD %0d %d",$time,tick);
    if (dut.txf_rx_valid && dut.txf_rx_ready)
      $display("MAC %0d %h",$time,dut.txf_rx_data);
    if (`Q.bad || `Q.ok) $display("RESOLVE %0d %b %d",$time,`Q.ok,tick);
  end
  always @(negedge tx) if (!rst && tx_en)
    $display("PIN %0d %h %d",$time-20,txd,tick-1);
  initial begin
    if (!$value$plusargs("words=%d",words) || words>65536 || !$value$plusargs("tail=%d",tail)) $fatal(1,"input");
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
    if (dut.core.route.pending!=0 || `Q.used!=0 || `Q.depth!=0 || tx_en || `Q.pend || dut.core.net_st_rx_valid)
      $fatal(1,"not drained");
    $display("FULL %0d %d",$time,blocked);
    $display("END %0d %d",$time,tick);
    $finish;
  end
