// SPDX-License-Identifier: Apache-2.0
// Only the cover task uses this driver. A short frame makes end/restart
// witnesses inexpensive. The formal proof does not restrict frame length.
module witness(input clk_tx);
  (* anyconst *) reg [3:0] scenario;
  reg [7:0] tick = 0;
  always @(posedge clk_tx) tick <= tick + 1'b1;
  // First request at 23. Launch D at 38. Six bytes then IFG at 51.
  wire rst_tx = (scenario == 12 && tick == 38);
  wire valid = !(scenario == 13 && tick == 41);
  wire last = tick >= 49;
  wire err = scenario == 14 && last;
  wire mute = (scenario == 1 && tick == 23) ||
              (scenario == 2 && tick == 31) ||
              (scenario >= 3 && scenario <= 9 && tick == 35+scenario) ||
              (scenario == 10 && tick >= 51 && tick <= 75) ||
              (scenario >= 11 && tick == 26);
  compare pair(
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(1'b0),
    .mute(mute), .frames_valid(valid), .frames_data({8'hdd,last,err})
  );
endmodule
