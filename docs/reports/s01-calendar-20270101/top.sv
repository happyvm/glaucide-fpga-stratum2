// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module calendar_tb;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  reg [4:0] symbol=0,feed[0:4095];
  integer pn,ps,li,ticks,words;
  time fast_edge=0, net_edge=0, close_tick=0, boundary=0, command=0, applied=0, tag=0, opened=0;
  integer local_hold=0, blocked=0, free_req=0, emitted=0, valid=0;
  localparam [31:0] MIDNIGHT=3644697600;
  reg [31:0] target;
  reg [95:0] threshold;
  always #5 clk=!clk;
  always #20 tx=!tx;
  initial begin #2; forever #20 rx=!rx; end
  initial begin
    if (!$value$plusargs("pn=%d",pn)) $fatal(1);
    #(pn); forever #10 net=!net;
  end
  initial begin
    if (!$value$plusargs("ps=%d",ps)) $fatal(1);
    #(ps); forever #20 sync=!sync;
  end
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1));
  initial begin
    if (!$value$plusargs("li=%d",li) || !$value$plusargs("ticks=%d",ticks)
        || !$value$plusargs("words=%d",words) || words>4096) $fatal(1);
    $readmemh("mii.hex",feed,0,words-1);
    repeat (12) @(negedge rx);
    rst=0;
    @(negedge clk);
    // Boot as in rust-review-20261222/leap.sv. No calendar preload.
    target=MIDNIGHT-(li==2);
    threshold={target,64'b0}-(96'd1<<58);
    dut.core.clock.acc=threshold-96'h2af31dc461*ticks;
    dut.core.epoch_time.epoch=1;
    dut.core.sync.engine.servo.st=4;
    dut.core.sync.engine.state.stored_epoch=1;
    dut.core.sync.engine.state.t4={MIDNIGHT-32'd2,32'b0};
    dut.core.sync.engine.servo.update_time={MIDNIGHT-32'd2,32'b0};
    dut.core.sync.engine.state.v=1;
    dut.core.sync.engine.state.s_st=1;
    dut.core.sync.engine.state.leap_vote=li[1:0];
    repeat (18) @(posedge sync);
    @(negedge sync);
    if (dut.core.sync.engine.servo.observed_epoch!=1) $fatal(1,"boot");
    dut.core.sync.engine.servo.need_correction=0;
    for (integer n=0;n<2;n++) begin
      if (n==1) wait(opened!=0);
      @(negedge rx);
      for (integer j=0;j<words;j++) begin
        symbol=feed[j]; @(negedge rx);
      end
      symbol=0;
    end
    repeat(2200) @(posedge rx);
    if (!fast_edge || !close_tick || !boundary || !command || !tag || !applied || !net_edge || !opened)
      $fatal(1,"missing events");
    if (local_hold!=31 || blocked!=2 || free_req!=2 || emitted!=2 || valid!=2)
      $fatal(1,"counts %d %d %d %d %d",local_hold,blocked,free_req,emitted,valid);
    if (net_edge-fast_edge>800 || command-boundary>250 || applied-command>90 ||
        tag-applied>130 || opened-command<1240 || boundary-net_edge<15613335) $fatal(1,"budget");
    $display("RESULT %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
       li,pn,ps,ticks,close_tick-fast_edge,net_edge-fast_edge,boundary-net_edge,
       command-boundary,applied-command,tag-applied,opened-tag);
    $finish;
  end
  initial begin #16000000; $fatal(1,"timeout"); end
  always @(posedge clk) if (!rst) begin
    if (!fast_edge && dut.core.clock.next_w>=threshold && threshold!=0) fast_edge=$time;
    if (!boundary && dut.core.clock.next_w[95:64]==target && target!=0) boundary=$time;
    if (dut.core.step_en) begin
      if (applied || !command || dut.core.step!=(li==1 ? -(96'd1<<64) : (96'd1<<64))) $fatal(1,"step");
      applied=$time;
    end
  end
  always @(posedge sync) if (!rst) begin
    if (!close_tick && dut.core.sync.engine.state.closing) close_tick=$time;
    if (dut.core.sync.engine.leaps_tx_valid) begin
      if (command || !dut.core.sync.engine.leaps_tx_ready || !dut.core.sync.engine.state.inhibit) $fatal(1,"leap");
      command=$time;
    end
    if (command && dut.core.sync.engine.state.inhibit) local_hold++;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.server.tx_guard) begin
      if (!net_edge) net_edge=$time;
      if (opened || dut.core.server.go || dut.core.rm_tx_valid ||
          (dut.core.rp_tx_valid && dut.core.rp_tx_data[1] && !dut.core.rp_tx_data[0])) $fatal(1,"leak");
    end else if (net_edge && !opened) opened=$time;
    if (dut.core.server.take_m) begin
      if (dut.core.server.tx_guard) blocked++;
      else free_req++;
    end
    if (dut.core.rm_tx_valid) emitted++;
    if (dut.core.rp_tx_valid && dut.core.rp_tx_data[1] && !dut.core.rp_tx_data[0]) valid++;
    if (dut.core.time_rw[15:0]==2 && !tag) tag=$time;
  end
endmodule
