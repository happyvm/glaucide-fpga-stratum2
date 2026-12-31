// SPDX-License-Identifier: Apache-2.0
// Independent resets, including reassertion and arbitrary clock pauses.
// Reference: parity of active TX edges since the last sampled TX reset.
// A NET reset discards the pending differences and sets the baseline to zero.
reg init_done = 0, parity = 0, baseline = 0;
reg [1:0] changes = 0;
reg cleared = 0, saw_tick = 0, lost_phase = 0, restarted = 0;
always @($global_clock) begin
    init_done <= 1;
    if (!init_done) assume(!clk_tx && !clk_net);
    if (init_done) begin
        assert ($past(phase) == parity);
        assert ($past(tick) == changes[1]);
        if (cleared) assert (!$past(tick) && !$past(remaining));
        if (clk_net && !$past(clk_net)) begin
            cleared <= $past(rst_net);
            if ($past(rst_net)) begin
                baseline <= 0;
                changes <= 0;
                if (saw_tick) restarted <= 1;
            end else begin
                changes <= {changes[0], baseline != parity};
                baseline <= parity;
                if (changes[1]) saw_tick <= 1;
            end
        end
        if (clk_tx && !$past(clk_tx)) begin
            parity <= $past(rst_tx) ? 0 : !parity;
            if ($past(rst_tx) && parity && saw_tick) lost_phase <= 1;
        end
    end
    cover(restarted && cleared && lost_phase);
    cover(restarted && !cleared && changes[1] && lost_phase);
    cover(!restarted && lost_phase && baseline && !parity);
end
endmodule
