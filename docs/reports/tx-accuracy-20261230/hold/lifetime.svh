// SPDX-License-Identifier: Apache-2.0
// Local composition. The 12/17-word server source can stall on every beat.
// Headers can arrive arbitrarily early. Ignore reserve, even for competitors.
module lifetime(
    input clk, input rst, input send, input sign, input history, input rate,
    input rollback, input header, input payload_ready, input [4:0] grants,
    input finish_peer, input finish_server,
    input [352:0] meta, input [1:0] req_ready,
    input [7:0] delay4, input [7:0] delay6
);
    wire ready, active, pull, take;
    wire [37:0] beat;
    reg [4:0] pos = 0;
    reg long_reply = 0;
    wire push = send && ready;
    wire last = pos == (long_reply ? 16 : 11);
    wire at40 = push && pos == 10;
    wire abort = last && rollback;
    reg mode = 0;
    always @(posedge clk) begin
        if (rst) begin
            pos <= 0;
            long_reply <= 0;
            mode <= 0;
        end else if (push) begin
            if (pos == 0) long_reply <= sign;
            if (at40) mode <= !rate && !history;
            pos <= last ? 0 : pos + 1;
        end
    end
    arty_top_txhdl_chan #(.W(38)) rp(clk, rst, {32'b0, 4'hf, last, abort}, push,
                                      ready, beat, active, pull);
    arty_top_core_route route(
        .rst_net(rst), .clk_net(clk), .rst(rst),
        .meta_data(meta), .meta_valid(header), .meta_ready(take),
        .reply_data(beat), .reply_valid(active), .reply_ready(pull),
        .poll4(grants[0] ? delay4 : 8'd0), .poll6(grants[1] ? delay6 : 8'd0),
        .control4(grants[2]),
        .control6(grants[3]), .arp(grants[4]),
        .finished(finish_peer || finish_server), .track(1'b1),
        .req4_ready(req_ready[0]), .req6_ready(req_ready[1]),
        .pay4_ready(payload_ready), .pay6_ready(payload_ready)
    );
    // Attribute a terminal FCS beat to exactly one admitted job.
    reg [6:0] peers = 0;
    reg ipv6 = 0, signed_payload = 0;
    reg live = 0, delivered = 0, latched = 0, saved = 0, failed = 0;
    wire [6:0] arrivals = {6'd0,grants[0]} + grants[1] + grants[2] + grants[3] + grants[4];
    wire [7:0] total = {1'b0,peers} + arrivals + live + take;
    wire end_payload = active && pull && beat[1];
    always @* begin
        assume(!grants[0] || delay4 != 0);
        assume(!grants[1] || delay6 != 0);
        assume(!finish_peer || peers != 0);
        assume(!finish_server || (live && delivered));
        assume(!(finish_peer && finish_server));
        assume(total <= 64);
        assert(!take || !live);
        assert(!at40 || (live && !latched && !delivered));
        assert(!latched || (live && mode == saved));
        assert(!end_payload || (latched && !delivered));
        assert(!finish_server || (latched && saved == mode));
        assert(!delivered || (live && latched && pos <= 2));
        if (!rst) begin
            cover(finish_server && mode && !failed);
            cover(finish_server && !mode && !failed);
            cover(finish_server && failed);
            cover(finish_server && ipv6 && signed_payload && !failed);
            cover(delivered && pos == 2 && !ready && finish_peer);
            cover(finish_server && pos == 2 && !ready);
        end
    end
    always @(posedge clk) begin
        if (rst) begin
            peers <= 0;
            live <= 0;
            delivered <= 0;
            latched <= 0;
            saved <= 0;
            failed <= 0;
        end else begin
            peers <= peers + arrivals - finish_peer;
            if (take) begin
                live <= 1;
                ipv6 <= meta[352];
            end
            if (at40) begin
                latched <= 1;
                signed_payload <= long_reply;
                saved <= !(history || rate);
            end
            if (end_payload) begin
                delivered <= 1;
                failed <= beat[0];
            end
            if (finish_server) begin
                live <= 0;
                latched <= 0;
                delivered <= 0;
            end
        end
    end
endmodule
