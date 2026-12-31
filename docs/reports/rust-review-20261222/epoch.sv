// SPDX-License-Identifier: Apache-2.0
// Read the 59-word diagnostics before and after a generation change.
module tb;
  reg clk=0,rst=1,epoch=0,fire=0;
  always #5 clk=~clk;
  reg [364:0] smp=0;
  reg [437:0] stat=0;
  reg [493:0] sel=0;
  wire [543:0] measurements;
  wire [287:0] peers;
  wire [59*32-1:0] combined={1024'b0, measurements, peers, 32'b0};
  arty_debug_samples a(clk,rst,fire,fire,fire,smp,stat,sel,measurements);
  arty_debug_peers b(clk,rst,epoch,fire,fire,fire,smp,stat,sel,peers);
  integer n;
  task dump;
    begin
      $write("D 7");
      for(n=58;n>=0;n=n-1) $write(" %08x",combined[32*n+:32]);
      $display("");
    end
  endtask
  initial begin
    @(negedge clk); rst=0;
    smp[361:298]=64'h0000000100000000;
    stat[434]=1; stat[433:370]=smp[361:298]; stat[177:160]={8'd1,8'd1,2'd0};
    sel[492]=1; sel[489:426]=smp[361:298];
    fire=1;
    @(negedge clk); fire=0; dump();
    epoch=1;
    @(negedge clk); dump();
    $finish;
  end
endmodule
