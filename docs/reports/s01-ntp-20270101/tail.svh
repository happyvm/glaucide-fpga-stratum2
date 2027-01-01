// SPDX-License-Identifier: Apache-2.0
// An unavailable payload of a later selection is irrelevant until the
// last of the earlier frames has reached the FCS. Outside purge and
// boundary events, a hole cannot leave two headers outstanding.
always @(posedge clk_net) if (!rst_net) begin
    if (!cap_drain && !purging && !b_rx_valid && !prefix_take[1] && !launch)
        assert (debt<=1);
    cover (debt==2 && !b_rx_valid && !cap_drain && !purging);
end
endmodule
