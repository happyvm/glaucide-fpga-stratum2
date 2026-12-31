// SPDX-License-Identifier: Apache-2.0
// Observe the generated synchronizer on both original clocks. One
// clean service interval, asynchronous releases in either order.
reg started = 0, pending_edge = 0, parity = 0;
reg tx_up = 0, net_up = 0;
reg [1:0] history = 0;
reg first_net = 0, first_tx = 0;
reg [2:0] pause = 0;
always @($global_clock) begin
    started <= 1;
    if (!started) assume(!clk_tx && !clk_net);
    if (started) begin
        // At most one active TX edge in each NET interval. A simultaneous
        // edge belongs to the NEXT interval (nonblocking RTL assignments).
        if (clk_net && !$past(clk_net)) begin
            if ($past(rst_net)) begin
                assume(!net_up);
                history <= 0;
            end else begin
                net_up <= 1;
                if (!tx_up) first_net <= 1;
                history <= {history[0], net_up ? pending_edge : parity};
                if (pending_edge) pause <= 0;
                else if (pause != 7) pause <= pause + 1;
            end
            pending_edge <= 0;
        end
        if (clk_tx && !$past(clk_tx)) begin
            if ($past(rst_tx)) assume(!tx_up);
            else begin
                tx_up <= 1;
                if (!net_up) first_tx <= 1;
                parity <= !parity;
                if (net_up && !(clk_net && !$past(clk_net))) assume(!pending_edge);
                pending_edge <= 1;
            end
        end
    end
    if (started) assert ($past(phase) == parity);
    if (net_up) begin
        assert ($past(sample) == (parity ^ pending_edge));
        assert ($past(sample ^ stable) == history[0]);
        assert ($past(stable ^ prior) == history[1]);
        assert ($past(tick) == history[1]);
    end
    cover(first_net && tick && !first_tx);
    cover(first_tx && tick && !first_net);
    cover(net_up && tx_up && pause == 7 && pending_edge);
end
endmodule
