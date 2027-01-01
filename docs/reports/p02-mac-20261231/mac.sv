// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module mac;
  reg clk_net=0, clk=0, clk_tx=0, rst=1, launch=0;
  wire rst_tx=rst, rst_net=rst;
  always #10 clk_net = !clk_net;
  always #5 clk = !clk;
  integer phase;
  initial begin
    if (!$value$plusargs("phase=%d",phase)) $fatal(1,"phase");
    #(phase);
    forever #20 clk_tx = !clk_tx;
  end
  wire [47:0] local_mac=@MAC;
  wire [31:0] local_ip4=@IP;
  wire compare=$test$plusargs("expired") || $test$plusargs("classic");
  wire bench_real_time=1;
  reg [95:0] fast_time=0;
  wire [139:0] st_tx_data;
  wire [15:0] body_len;
  wire [3:0] txd;
  wire debug_sfd_toggle, control4, control6;
  wire [32:0] debug_sfd_sample;
  wire st_tx_valid, tx_sfd, tx_underrun, tx_mute, tx_en, arp_grant, finished;
  integer net_count=0, sys_count=0, waiting=0;
  wire reserve = (net_count % 31)<6;
  wire st_tx_ready = sys_count%23 == 1;
  wire [335:0] head[0:4];
  wire [37:0] data[0:4];
  wire [4:0] request, sending, grant, take;
  reg [335:0] headers[0:39];
  reg [37:0] words[0:799];
  initial begin
    $readmemh("headers.hex",headers);
    $readmemh("words.hex",words);
  end
  // NETLIST
  genvar i;
  for (i=0;i<5;i=i+1) begin: src
    integer id=i*8, index=0;
    reg active=0;
    wire permitted = (net_count+3*i)%11 != 0;
    assign request[i]=launch && !active && id<(i+1)*8;
    assign head[i]=headers[id];
    assign data[i]=words[20*id+index];
    assign sending[i]=active && permitted;
    always @(posedge clk_net) begin
      if (rst) begin
        id<=i*8;
        active<=0;
        index<=0;
      end else begin
        if (request[i] && grant[i]) begin
          active<=1;
          $display("I %0d %0d",$time,id);
        end
        if (sending[i] && take[i]) begin
          if (data[i][1]) begin
            active<=0;
            index<=0;
            id<=id+1;
          end else index<=index+1;
        end
      end
    end
  end
  always @(posedge clk_net) if (!rst) begin
    net_count<=net_count+1;
    if (a4r_tx_valid) $display("A4 %0d %0d",$time,a4r_tx_data[63:56]);
    if (a6r_tx_valid) $display("A6 %0d %0d",$time,a6r_tx_data[295:288]);
    if (eh_tx_valid) $display("E %0d %0d",$time,eh_tx_data[23:16]);
    if (finished) $display("F %0d",$time);
  end
  always @(posedge clk) if (!rst) begin
    sys_count<=sys_count+1;
    fast_time<=fast_time+96'd184467440737;
    if (tx_path.store.commit) $display("C %0d %h",$time,tx_path.store.cookie_data);
    if (tx_path.store.rewind) $display("R %0d",$time);
    if (tx_path.store.sfd_e) begin
      if (tx_path.store.now !== fast_time[95:32]-64'd86) $fatal(1,"SFD bias");
      $display("S %0d %h",$time,tx_path.store.now);
    end
    if (tx_path.store.ok_e) $display("O %0d",$time);
    if (tx_path.store.bad_e) $display("B %0d",$time);
    if (tx_path.store.pend && !st_tx_ready) waiting<=waiting+1;
    if (st_tx_valid) $display("T %0d %h",$time,st_tx_data);
  end
  always @(negedge clk_tx) if (!rst) begin
    if (tx_en===1'b1) $display("D %0d %x",$time,txd);
    else if (tx_en!==1'b0) $fatal(1,"unknown enable");
    if (tx_underrun!==0 || (!compare && tx_mute!==0)) $fatal(1,"TX fault");
  end
  initial begin
    repeat(10) @(negedge clk_tx);
    @(negedge clk_net);
    #1 rst=0;
    repeat (30) @(negedge clk_net);
    launch=1;
    if ($test$plusargs("restart") || $test$plusargs("tailreset")) begin
      @(posedge clk);
      if ($test$plusargs("tailreset")) begin
        while (!(st_tx_valid && |st_tx_data[139:64])) @(posedge clk);
        if (!tx_en) $fatal(1,"reset missed the MII tail");
      end else begin
        while (!tx_path.store.commit) @(posedge clk);
      end
      @(negedge clk);
      #1 rst=1;
      launch=0;
      repeat(12) @(negedge clk_tx);
      @(negedge clk_net);
      #1;
      $display("RESET %0d",$time);
      rst=0;
      repeat (30) @(negedge clk_net);
      launch=1;
    end
    repeat(15000) @(negedge clk_tx);
    if (tx_path.store.used || tx_path.store.depth || tx_path.store.unres ||
        tx_path.store.pend || request || sending || tx_en || waiting==0)
        $fatal(1,"not drained or no stall");
    $display("END %0d %0d",$time,waiting);
    $finish;
  end
endmodule
