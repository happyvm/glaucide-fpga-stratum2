// SPDX-License-Identifier: Apache-2.0
// Independent tagged slot, arbitrary address and downstream stalls.
(* anyconst *) reg [1:0] slot;
reg seen=0;
reg [32:0] observation;
always @(posedge clk_sync)
  if (rst_sync) seen<=0;
  else begin
    if (take && stats_data[436:435]==slot) begin
        seen<=1;
        observation<=stats_data[485:453];
    end
    if (seen) begin
      assert(evidence[slot]==observation);
      if (s_cmbi && ia==slot) assert(proof==observation);
    end
  end
endmodule
