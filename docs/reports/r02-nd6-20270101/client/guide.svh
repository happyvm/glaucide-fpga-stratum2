// Reachability only. Two remote IPv6 peers on one gateway.
module f_trial(input clk_net);
  reg [7:0] f_t = 0;
  always @(posedge clk_net) f_t <= f_t + 1;
  wire [31:0] f_tick = f_t < 30 ? 0 : 16;
  wire [15:0] f_epoch = (@STEP@ && f_t >= 48) ? 1 : 0;
  arty_top_core_client dut(
    @PINS@
  );
endmodule
