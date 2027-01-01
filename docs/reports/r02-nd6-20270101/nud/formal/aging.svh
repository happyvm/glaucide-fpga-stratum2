// SPDX-License-Identifier: Apache-2.0
// Accelerate just the age divider. The initial PRNG state selects
// a ReachableTime of 30 ticks for the first confirmed mapping.
module aging(input clk_net);
  localparam [127:0] IP = 128'hfe80_0000_0000_0000_0000_0000_0000_0001;
  localparam [47:0] MAC = 48'h0200_0000_0001;
  (* anyconst *) reg [1:0] scenario;
  reg [7:0] step = 0;
  wire [49:0] rsp;
  wire valid, rsp_valid;
  wire renew = step == 129 && scenario == 2;
  wire refresh = step == 129 && scenario == 1;
  arty_top_core_nbr dut (
    .rst(1'b0), .rst_net(1'b0), .clk_net(clk_net), .flush(1'b0),
    .learn_data({IP,MAC,1'b0,1'b0,refresh,1'b0,1'b1,1'b1}),
    .learn_valid(step == 0 || renew || refresh),
    .lookup_data(IP), .lookup_valid(1'b1), .rsp_ready(1'b1),
    .rsp_valid(rsp_valid), .rsp_data(rsp),
    .nd_used(1'b0), .nud_status(3'b100), .nud_valid(valid)
  );
  reg quiet = 1;
  always @(posedge clk_net) begin
    step <= step + 1'b1;
    quiet <= quiet && !valid;
    if (quiet && rsp_valid) begin
      cover (step == 128 && rsp[49]);
      cover (step == 129 && !rsp[49]);
      cover (step == 130 && scenario == 1 && !rsp[49]);
      cover (step == 130 && scenario == 2 && rsp[49]);
    end
  end
endmodule
