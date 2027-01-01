// SPDX-License-Identifier: Apache-2.0
// Strengthening invariants of the real producer for the linked induction.
always @(posedge clk_net) begin
    assert (nd_flight == in_flight);
    assert (!solicitation || (ck2 || ck3 || generating || sending));
    assert (!(waiting || in_flight) || (!solicitation && !rs0 && !rs1));
    assert (!nd_result || f_busy);
    assert (!f_busy || !resolve_ready);
end
