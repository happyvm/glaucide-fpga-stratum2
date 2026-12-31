// SPDX-License-Identifier: Apache-2.0
// Isolated route with scheduled input handshakes and FCS completions.
module rounds;
  reg clk=0, reset=0, finish=0, request=0, valid=0, last=0;
  reg [4:0] grants=0;
  reg [352:0] meta=48;
  wire mask, accept, go, v4, v6;
  integer span=0, longest=0, taken=0, issued=0, ends=0;
  integer debt=0, edge_no=0;
  arty_top_core_route dut(
    .clk_net(clk),.rst_net(reset),.rst(reset),.track(1'b1),
    .meta_data(meta),.meta_valid(request),.meta_ready(accept),
    .reply_data({36'd0,last,1'b0}),.reply_valid(valid),.reply_ready(go),
    .poll4(grants[0]?8'd192:8'd0),.poll6(grants[1]?8'd192:8'd0),
    .control4(grants[2]),.control6(grants[3]),.arp(grants[4]),
    .finished(finish),.req4_valid(v4),.req6_valid(v6),
    .req4_ready(1'b1),.req6_ready(1'b1),.pay4_ready(1'b1),.pay6_ready(1'b1),
    .reserve(mask)
  );
  task automatic tick(input [4:0] other, input terminal, input masked, input admission);
    integer adds;
    begin
      grants=other;
      finish=terminal;
      #2;
      if (mask!==masked || accept!==admission || go!==valid ||
          v4!==(admission && !meta[352]) || v6!==(admission && meta[352]))
        $fatal(1,"edge %d mask %d expected %d grant %d expected %d body %d expected %d",
               edge_no,mask,masked,accept,admission,go,valid);
      if ((mask && other) || (terminal && debt==0) || (admission && (other||debt)))
        $fatal(1,"invalid environment at %d",edge_no);
      span = mask ? span+1 : 0;
      if (span>longest) longest=span;
      adds = other[0]+other[1]+other[2]+other[3]+other[4];
      issued=issued+adds;
      taken=taken+admission;
      ends=ends+terminal;
      debt=debt+adds+admission-terminal;
      clk=1;
      #2;
      if (dut.pending!==debt[6:0]) $fatal(1,"bad debt at %d",edge_no);
      clk=0;
      #2;
      edge_no=edge_no+1;
    end
  endtask
  task automatic clear;
    begin
      grants=0; finish=0; request=0; valid=0; reset=1;
      #2; clk=1; #2; clk=0; #2; reset=0;
      if (dut.pending!==0 || mask!==0) $fatal(1,"dirty reset");
      span=0;longest=0;taken=0;issued=0;ends=0;debt=0;edge_no=0;
      request=1;
    end
  endtask
  task automatic reply(input integer limit, input integer words, input terminal);
    integer k;
    begin
      for (k=1;k<=limit;k=k+1) begin
        valid=k<=words;
        last=k==words;
        tick(0,terminal && k==limit,1,0);
      end
      valid=0; last=0;
    end
  endtask
  task automatic report(input [8*24-1:0] name);
    $display("%0s,%0d,%0d,%0d,%0d,%0d,%0d",name,edge_no,issued,taken,ends,debt,longest);
  endtask
  integer n,i,count,interval,k,words;
  initial begin
    $display("case,edges,other_grants,replies,terminal_beats,pending,max_mask");
    clear();
    // Every open interval contains a competing offer. Rotate all 31
    // nonempty subsets and interleave packet classes and response families.
    for (n=0;n<496;n=n+1) begin
      meta[352]=n[0];meta[15:0]=n[1]?68:48;
      words=n[1]?17:12;
      tick(n%31+1,0,0,0);
      count=debt;
      for (i=0;i<count;i=i+1) begin
        interval=200+((n*17+i*557)%950);
        repeat (interval-1) tick(0,0,1,0);
        tick(0,1,1,0);
      end
      tick(0,0,1,1);
      reply(n[1]?197:52,words,1);
    end
    if (taken!=496 || issued!=1280 || debt || ends!=1776 || mask) $fatal(1,"rounds");
    report("continuous");

    // Exhaust both timers consecutively. Reopen even with a late FCS.
    clear();
    tick(16,0,0,0);
    repeat (16381) tick(0,0,1,0);
    tick(0,1,1,0);
    tick(0,0,1,1);
    reply(352,12,0);
    tick(4,1,0,0);
    if (longest!=16735 || debt!=1) $fatal(1,"mask boundary");
    tick(0,1,1,0);
    tick(0,0,1,1);
    reply(52,12,1);
    report("longest");

    // Counterexample without a bound on downstream progress. A new
    // competitor enters on each timeout, precisely at the previous end.
    clear();
    tick(4,0,0,0);
    for (n=0;n<32;n=n+1) begin
      repeat (16383) tick(0,0,1,0);
      tick(4,1,0,0);
    end
    if (taken || debt!=1 || longest!=16383) $fatal(1,"slow service");
    report("slow_service");
    tick(0,1,1,0);
    tick(0,0,1,1);
    reply(52,12,1);
    report("slow_recovery");

    // No false retirement when the drain is interrupted by reset.
    tick(31,0,0,0);
    tick(0,1,1,0);
    clear();
    tick(0,0,0,1);
    reply(52,12,1);
    report("reset");
  end
endmodule
