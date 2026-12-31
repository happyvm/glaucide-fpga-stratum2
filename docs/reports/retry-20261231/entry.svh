// SPDX-License-Identifier: Apache-2.0
module entry(input clk, input reset, input offer, input last,
             input r0, input r1, input p0, input last0, input mask,
             input ip_request, input ip_payload, input end_ip);
    wire ar, av, br, bv, cr, cv, ready, owned, collecting;
    wire a_final, c_final, a_tail, c_tail;
    wire qr, qv, rr, rv;
    wire [37:0] a, b, c;
    wire accepted = offer && ready;
    arty_top_txhdl_chan #(.W(38)) cy(clk, reset, {36'd0,last,1'b0}, accepted,
        ready, a, av, ar, a_final, a_tail);
    arty_top_core_uarbFAMILY uarb(
        .clk_net(clk),.rst_net(reset),.rst(1'b0),.owned(owned),
        .r0_valid(r0),.r1_valid(r1),.reserve(mask),.p0_valid(p0),.p0_data({36'd0,last0,1'b0}),
        .p1_data(a),.p1_valid(av),.p1_ready(ar),.req_valid(qv),.req_ready(qr),
        .payload_data(b),.payload_valid(bv),.payload_ready(br));
    arty_top_txhdl_chan #(.W(38)) uy(clk, reset, b, bv, br, c, cv, cr, c_final, c_tail);
    // Only occupancy matters for the header. The data bus has no path to take_r.
    arty_top_txhdl_chan #(.W(HEADER)) uq(.clk(clk),.rst(reset),.tx_data({HEADER{1'b0}}),
        .tx_valid(qv),.tx_ready(qr),.rx_valid(rv),.rx_ready(rr));
    arty_top_core_udpFAMILY_tx udp(
        .clk_net(clk),.rst_net(reset),.rst(1'b0),.collecting(collecting),.end_ip(end_ip),
        .req_valid(rv),.req_ready(rr),.payload_data(c),.payload_valid(cv),.payload_ready(cr),
        .ip_req_ready(ip_request),.ip_payload_ready(ip_payload));
    reg [3:0] prefix = 0;
    always @(posedge clk) begin
        if (reset) prefix <= 0;
        else if (accepted)
            prefix <= last ? 0 : prefix < 10 ? prefix + 1 : 10;
        if (!reset && accepted && prefix == 10) begin
            assert (owned && collecting);
            assert (!a_final && !c_final && !a_tail);
            assert (!c_tail);
            cover (av && cv && !last);
            cover (!av && !cv && !last);
            cover (av && !cv && !last);
            cover (!av && cv && !last);
        end
    end
endmodule
