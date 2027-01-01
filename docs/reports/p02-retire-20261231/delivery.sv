// SPDX-License-Identifier: Apache-2.0
module delivery(input clk, input sys, input net, input reset,
                input [139:0] st_tx_data, input st_tx_valid);
    wire clk_net = clk;
    wire rst = reset, rst_net = reset;
    wire st_tx_ready, st_rx_valid, st_rx_ready;
    wire net_st_tx_valid, net_st_tx_ready, net_st_rx_valid, net_st_rx_ready;
    wire [139:0] st_rx_data, net_st_tx_data, net_st_rx_data;
    wire [127:0] tx_stamp;
    wire [11:0] stamp_present;
    wire client_present;
    wire [5:0] observed;
    // INSERT_INSTANCES

    // Sources may stall either clock indefinitely. Each bit is the next
    // edge required for a transfer already accepted at the store output.
    reg launch = 0, n1 = 0, n2 = 0, n3 = 0;
    reg s1 = 0, s2 = 0, release_sys = 0;
    wire [6:0] path = {launch,n1,n2,n3,s1,s2,release_sys};
    reg [139:0] saved = 0, delivery_word = 0;
    reg present = 0;
    wire take = sys && st_tx_valid && st_tx_ready;
    reg flushed_sys = 0, flushed_net = 0;
    always @(posedge clk) begin
        if (reset) assume (sys && net);
        assert ((path & (path-1'b1)) == 0);
        assert (observed == {n1,n2,n3,s1,s2,|path[5:0]});
        assert (st_tx_ready == !path);
        assert (st_rx_valid == (|path));
        if (|path) assert (st_rx_data == saved);
        assert (st_rx_ready == release_sys);
        assert (!present || !(n2 || n3));
        assert (net_st_tx_valid == n3);
        if (n3) assert (net_st_tx_ready && net_st_tx_data == saved);
        assert (net_st_rx_valid == present && net_st_rx_ready == present);
        assert (client_present == (present && delivery_word[139]));
        assert (stamp_present[11] == (present && !delivery_word[139]));
        if (present) begin
            assert (net_st_rx_data == delivery_word);
            assert (tx_stamp == delivery_word[127:0]);
            if (!delivery_word[139]) assert (stamp_present[10:0] == delivery_word[138:128]);
        end
        if (reset) begin
            flushed_sys <= |path;
            flushed_net <= present;
            launch <= 0;
            n1 <= 0;
            n2 <= 0;
            n3 <= 0;
            s1 <= 0;
            s2 <= 0;
            release_sys <= 0;
            present <= 0;
        end else begin
            if (take) saved <= st_tx_data;
            if (sys) launch <= take;
            n1 <= (sys && launch) || (!net && n1);
            if (net) begin
                n2 <= n1;
                n3 <= n2;
                present <= n3;
                if (n3) delivery_word <= saved;
            end
            s1 <= (net && n3) || (!sys && s1);
            if (sys) begin
                s2 <= s1;
                release_sys <= s2;
            end
            cover (flushed_sys && net && client_present);
            cover (flushed_net && net && stamp_present[11] && |tx_stamp);
            cover (net && present && n1 && saved != delivery_word);
        end
    end
endmodule
