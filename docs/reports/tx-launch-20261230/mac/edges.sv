// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Independent delta-cycle check of the split MAC with clk_tx stopped
// immediately before or after a launch. The other clocks are not modelled.
module edges;
  reg clk_tx = 0, rst_tx = 1;
  wire tx_en, sfd;
  wire [3:0] txd;
  arty_top_mii_tx dut(
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(1'b0),
    .frames_valid(1'b1), .frames_data({8'hdd,1'b1,1'b0}),
    .txd(txd), .tx_en(tx_en), .sfd(sfd)
  );
  integer scenario, t, n, launches, bodies, cancelled, waits;
  reg [6:0] held;
  reg predicted;
  initial begin
    $display("scenario,launches,body_d,cancelled,pauses");
    for (scenario = 0; scenario < 5; scenario = scenario + 1) begin
      rst_tx = 1;
      #20 clk_tx = 1; #20 clk_tx = 0;
      n = 0; launches = 0; bodies = 0; cancelled = 0; waits = 0;
      for (t = 0; t < 84; t = t + 1) begin
        rst_tx = (scenario == 3 && t == 38) || (scenario == 4 && t == 39);
        #20;
        if ((scenario == 1 && t == 38) || (scenario == 2 && t == 39)) begin
          held = {txd,tx_en,sfd,dut.o_sfd};
          #100000;
          if ({txd,tx_en,sfd,dut.o_sfd} !== held) $fatal(1,"changed while stopped");
          waits = waits + 1;
        end
        if (sfd !== (n == 15)) $fatal(1,"incorrect pre-edge port at %0d",t);
        if (sfd && rst_tx) cancelled = cancelled + 1;
        predicted = sfd && !rst_tx;
        clk_tx = 1;
        #1; // Observe results of this very edge after NBA assignments.
        if (dut.o_sfd !== predicted) $fatal(1,"marker at %0d",t);
        if (rst_tx && {tx_en,txd,sfd} !== 6'd0) $fatal(1,"reset at %0d",t);
        n = tx_en ? n + 1 : 0;
        if (predicted !== (n == 16)) $fatal(1,"position at %0d",t);
        if (n > 0 && n < 16 && txd !== 5) $fatal(1,"preamble");
        if (n >= 16 && txd !== 13) $fatal(1,"marker or body missing");
        if (predicted) launches = launches + 1;
        if (n > 16) bodies = bodies + 1;
        #19 clk_tx = 0;
      end
      if (launches != (scenario == 3 ? 1 : 2) ||
          bodies != (scenario >= 3 ? 2 : 4) ||
          cancelled != (scenario == 3) ||
          waits != (scenario == 1 || scenario == 2)) $fatal(1,"scenario %0d",scenario);
      $display("%0d,%0d,%0d,%0d,%0d",scenario,launches,bodies,cancelled,waits);
    end
  end
endmodule
