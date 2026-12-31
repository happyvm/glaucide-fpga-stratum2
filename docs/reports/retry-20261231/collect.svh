// SPDX-License-Identifier: Apache-2.0
// Start at the accepted transfer of bytes 40..43. Initial FIFO contents
// belong to this poll, are non-terminal and precede the observed word.
module collect(input clk, input [31:0] arbitrary, output checked);
    localparam FINISH = SIGNED_MODE ? 132 : 7;
    reg [7:0] elapsed = 0;
    reg [7:0] rank = SIGNED_MODE ? 127 : 2;
    reg [3:0] sent = 0, received = 0;
    reg [31:0] history [0:6];
    wire [37:0] a, b, c;
    wire ar, av, br, bv, cr, cv, ready, published;
    wire [1:0] x, y;
    wire computing = SIGNED_MODE && rank <= 125 && rank > 5;
    wire put = rank != 0 && !computing && ready;
    wire [37:0] word = {arbitrary,4'hf,rank == 1,1'b0};
    first_fifo #(.W(38)) cy(clk, 1'b0, word, put, ready, a, av, ar, x);
    arty_top_core_uarbFAMILY uarb(
        .clk_net(clk),.rst_net(1'b0),.rst(1'b0),.p1_data(a),.p1_valid(av),.p1_ready(ar),
        .payload_data(b),.payload_valid(bv),.payload_ready(br));
    second_fifo #(.W(38)) uy(clk, 1'b0, b, bv, br, c, cv, cr, y);
    arty_top_core_udpFAMILY_tx udp(
        .clk_net(clk),.rst_net(1'b0),.rst(1'b0),.payload_data(c),.payload_valid(cv),
        .payload_ready(cr),.ip_req_ready(1'b0),.published(published));
    reg [2:0] ahead = 0;
    wire [2:0] before_poll_word = elapsed == 0 ? x[0]+y[0]+y[1]+3'd0 : ahead;
    wire observed = cr && before_poll_word == 0;
    wire [3:0] words = SIGNED_MODE ? 7 : 2;
    always @(posedge clk) begin
        elapsed <= elapsed + 1;
        if (computing || put) rank <= rank - 1;
        if (put) begin
            history[sent] <= arbitrary;
            sent <= sent + 1;
        end
        ahead <= before_poll_word - (cr && before_poll_word != 0);
        if (observed) received <= received + 1;
    end
    assign checked = elapsed == 0 ? put && !published : (
        (!observed || (received < sent && c[37:6] == history[received] &&
            c[5:0] == {4'hf,received == words-1,1'b0})) &&
        (!published || received == words) &&
        (elapsed != FINISH || (published && received == words && rank == 0)));
endmodule
