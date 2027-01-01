// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) begin
    assert (!nud_tx || (rs0 || rs1 || solicitation));
    assert (!nud_tx || (!waiting && !in_flight && !nud_flight));
    assert (!nud_flight || (!waiting && !in_flight && !rs0 && !rs1 && !solicitation));
end
