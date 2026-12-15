// SPDX-License-Identifier: Apache-2.0
// Only used in the load-test image. These taps never back-pressure the core.
module arty_debug_load (
    input wire clk_net, rst_net,
    input wire clk_rx, rst_rx, rx_sfd,
    input wire clk_tx, rst_tx, tx_sfd, tx_underrun,
    input wire reply_fire, reply_last,
    input wire [7:0] reply_stratum,
    output wire [5:0] events
);
    reg first_word;
    always @(posedge clk_net) begin
        if (rst_net) first_word <= 1'b1;
        else if (reply_fire) first_word <= reply_last;
    end

    wire reply_begin = first_word & reply_fire;
    assign events[2] = reply_begin & (reply_stratum > 8'd0) & (reply_stratum < 8'd16);
    // This server only emits RATE as a stratum-zero response.
    assign events[1] = reply_begin & (reply_stratum == 8'd0);
    assign events[0] = reply_begin & (reply_stratum == 8'd16);

    arty_debug_event rx_mark (clk_rx, rst_rx, rx_sfd, clk_net, rst_net, events[5]);
    arty_debug_event tx_mark (clk_tx, rst_tx, tx_sfd, clk_net, rst_net, events[4]);
    arty_debug_event tx_abort (clk_tx, rst_tx, tx_underrun, clk_net, rst_net, events[3]);
endmodule

// Each input can pulse at most once per Ethernet frame. Even minimum frames
// space events far enough apart for both synchronizer stages at 50 MHz.
module arty_debug_event (
    input wire src_clk, src_rst, pulse,
    input wire dst_clk, dst_rst,
    output wire event_out
);
    reg toggle;
    (* ASYNC_REG = "TRUE" *) reg sync_first, sync_second;
    reg seen;

    always @(posedge src_clk) begin
        if (src_rst) toggle <= 1'b0;
        else if (pulse) toggle <= ~toggle;
    end

    always @(posedge dst_clk) begin
        if (dst_rst) begin
            sync_first <= 1'b0;
            sync_second <= 1'b0;
            seen <= 1'b0;
        end else begin
            sync_first <= toggle;
            sync_second <= sync_first;
            seen <= sync_second;
        end
    end

    assign event_out = sync_second ^ seen;
endmodule
