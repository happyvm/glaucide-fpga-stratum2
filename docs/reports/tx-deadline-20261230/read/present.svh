// SPDX-License-Identifier: Apache-2.0
// Check one transition from every legal occupancy, including reset.
// No environmental assumptions. An out-of-contract retirement from
// empty is excluded from this implication, not from the state space.
reg check_step = 1, expected = 0;
always @(posedge clk) begin
    check_step <= rst || (depth <= 64 && (!retire || depth != 0));
    expected <= !rst && (commit || (depth != 0 && (!retire || depth > 1)));
end
always @* begin
    assert(depth == cookie_wr - cookie_rd);
    if (check_step) begin
        assert(depth <= 64);
        assert(expected == (depth != 0));
    end
    cover(!rst && check_step && depth == 0 && commit);
    cover(!rst && check_step && depth == 1 && commit && retire);
    cover(!rst && check_step && depth > 1 && !commit && retire);
end
endmodule
