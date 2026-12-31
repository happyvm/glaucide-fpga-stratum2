// SPDX-License-Identifier: Apache-2.0
// This source is read only by the coverage task. The safety proof keeps
// the module inputs unconstrained, including the synchronous reset.
module launch_witness(input clk_tx);
  (* anyconst *) reg [2:0] scenario;
  reg [7:0] tick = 0;
  always @(posedge clk_tx) tick <= tick + 1'b1;
  wire rst_tx = (scenario == 1 && tick == 38) || (scenario == 2 && tick == 39);
  wire abort = scenario == 3;
  wire starvation = scenario == 4;
  wire last = !starvation || tick != 23;
  wire valid = !starvation || tick != 41;
  // A body byte 0xdd deliberately keeps presenting 0xd after the SFD.
  arty_top_mii_tx dut(
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(1'b0),
    .frames_valid(valid), .frames_data({8'hdd,last,abort})
  );
endmodule
