// SPDX-License-Identifier: Apache-2.0
// Concrete witnesses for the actual generated route. All inputs except
// the clock are driven explicitly. These traces complement induction.
module expiry(input clk_net);
  (* anyconst *) reg [1:0] scenario;
  reg [8:0] tick = 0;
  reg seen = 1;

  // All first metadata transfers occur at tick 1.
  // 0: a second signed header on the last reserved cycle.
  // 1: a simultaneous signed client poll, then the sink stalls throughout.
  // 2: the old signed poll still dominates the new, shorter one.
  // 3: maximum artificial inputs, repeated even during the reservation.
  wire overlap = scenario == 0;
  wire stalled = scenario == 1;
  wire earlier = scenario == 2;
  wire extreme = scenario == 3;
  wire [7:0] p4 = extreme ? 255 : (earlier && tick == 0 ? 192 : 0);
  wire [7:0] p6 = tick != 1 ? 0 : (stalled ? 192 : (earlier ? 64 : 0));
  wire [8:0] first = overlap ? 2 : (stalled ? 194 : (earlier ? 193 : 257));
  wire [8:0] last = first + (earlier ? 11 : 16);
  wire [8:0] until_tick = overlap ? 161 : (stalled ? 353 : (earlier ? 216 : 416));
  wire tx_meta = tick == 1 || (overlap && tick == 161);
  wire [352:0] descriptor = {scenario[0],336'd0,(earlier ? 16'd48 : 16'd68)};
  wire tx_word = tick >= 2 && (stalled || tick <= last);
  wire [37:0] word = {32'd0,4'hf,(tick == last && !stalled),1'b0};
  wire accept, pop, mask;

  arty_top_core_route dut (
    .clk_net(clk_net), .rst_net(1'b0), .rst(1'b0),
    .meta_data(descriptor), .meta_valid(tx_meta), .meta_ready(accept),
    .reply_data(word), .reply_valid(tx_word), .reply_ready(pop),
    .poll4(p4), .poll6(p6), .reserve(mask),
    .req4_ready(1'b1), .req6_ready(1'b1),
    .pay4_ready(!stalled), .pay6_ready(!stalled)
  );

  always @(posedge clk_net) begin
    tick <= tick + 1'b1;
    seen <= seen && (accept == tx_meta)
                 && (pop == (!stalled && tick >= first && tick <= last))
                 && (mask == (tick >= 2 && tick <= until_tick));
    cover (seen && tick == 418 && overlap);
    cover (seen && tick == 418 && stalled);
    cover (seen && tick == 418 && earlier);
    cover (seen && tick == 418 && extreme);
  end
endmodule
