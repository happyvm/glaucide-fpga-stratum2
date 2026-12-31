// SPDX-License-Identifier: Apache-2.0
// Experimental NET-domain grace period. Wait at least one full TX
// period of 2^19 edges before timing out an unconfirmed transmission.
reg [18:0] progress = 0;
reg [3:0] sampled = 0, mature = 0;
wire wrap = observed_tick && (&progress);
wire [3:0] keep_pending = awaiting_tx & ~retire & ~armed;
always @(posedge clk_net) begin
    if (rst_net) begin
        progress <= 0;
        sampled <= 0;
        mature <= 0;
    end else begin
        if (observed_tick) progress <= progress + 1'b1;
        sampled <= keep_pending & (sampled | {4{wrap}});
        mature <= keep_pending & (mature | (sampled & {4{wrap}}));
    end
end
wire can_expire = !tx_pending || |(mature & slot_bit);
