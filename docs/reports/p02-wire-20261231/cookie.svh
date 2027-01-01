// SPDX-License-Identifier: Apache-2.0
// Observe accepted octets at fixed Ethernet/IP offsets. The last accessed
// byte is 113. After that the parser can ignore the rest of the frame.
reg [7:0] offset = 0;
reg v4 = 0, v6 = 0, datagram = 0;
reg source123 = 0, destination123 = 0, request = 0, response = 0, has_tag = 0;
reg [15:0] folded = 0;
reg [10:0] slot = 0;
reg [63:0] token = 0;
wire [31:0] chunk = frames_data[37:6];
wire [15:0] left = chunk[31:16], right = chunk[15:0];
wire [7:0] payload_at = v6 ? 62 : 42;
wire [7:0] destination_at = v6 ? 38 : 30;
wire [7:0] transport_at = payload_at - 8;
wire [7:0] token_at = payload_at + (request ? 40 : 32);
wire [15:0] destination_hash = folded ^ left;
wire [9:0] plain = destination_hash ^ (destination_hash >> 10) ^ (v6 ? 10'h2d5 : 0);
wire selected = datagram && ((source123 && response) || (destination123 && request)) &&
                offset >= token_at + 8;
wire [75:0] expected = selected ? {request,slot,token} : 0;
wire accept_word = frames_valid && !word_blocked && (!frames_data[1] || !ring_blocked)
                   && !(frames_data[1] && frames_data[0]);
always @(posedge clk) begin
    assert (offset == {1'b0,word_pos,2'b00} && offset <= 116);
    assert (v4 == ip4 && v6 == ip6 && !(v4 && v6));
    assert (!(v4 || v6) || offset >= 16);
    assert (datagram == udp && (!datagram || (v4 || v6)));
    assert (ntp_source == source123 && ntp_destination == destination123);
    assert (ntp_request == request && ntp_reply == response);
    assert (v4 || v6 || !(request || response || source123 || destination123));
    assert (!(request && response));
    assert (wr == accept_word);
    assert (commit == (accept_word && frames_data[1]));
    if (v4 || v6) begin
        if (offset > destination_at && offset < transport_at) assert (folded == dst_fold);
        if (offset > transport_at) assert (slot == reply_slot);
        if (offset > transport_at + 4) assert (has_tag == signed_reply);
        if (offset > token_at) assert (token[63:48] == cookie_hi);
        if (offset > token_at + 2) assert (token[47:16] == cookie_mid);
        if (offset >= token_at + 8) assert (token[15:0] == cookie_lo);
    end
    if (commit) assert (cookie_data == expected);
    if (rst || (frames_valid && frames_data[1] && (frames_data[0] || accept_word))) begin
        offset <= 0;
        v4 <= 0;
        v6 <= 0;
        datagram <= 0;
        source123 <= 0;
        destination123 <= 0;
        request <= 0;
        response <= 0;
    end else if (accept_word) begin
        if (offset < 116) offset <= offset+4;
        if (offset == 12) begin
            v4 <= left == 16'h0800;
            v6 <= left == 16'h86dd;
        end
        if (offset == 20) datagram <= (v4 && chunk[7:0] == 17) || (v6 && chunk[31:24] == 17);
        if (offset + 2 == destination_at) folded <= right;
        if (offset > destination_at && offset + 2 < transport_at) folded <= (folded ^ chunk ^ (chunk >> 16));
        if (offset + 2 == transport_at) begin
            source123 <= (v4 || v6) && right == 123;
            slot <= {1'b0,plain};
        end
        if (offset == transport_at+2) begin
            destination123 <= (v4 || v6) && left == 123;
            has_tag <= right == 76;
        end
        if (offset + 2 == payload_at) begin
            request <= (v4 || v6) && chunk[10:8] == 3;
            response <= (v4 || v6) && chunk[10:8] == 4 && chunk[7:0] != 0;
        end
        if (offset == payload_at + 50 && has_tag && response)
            slot <= {1'b1,left[9:0]-10'd1};
        if (offset + 2 == token_at) token[63:48] <= right;
        if (offset == token_at + 2) token[47:16] <= chunk;
        if (offset == token_at + 6) token[15:0] <= left;
    end
end
`ifdef WITNESSES
reg [7:0] sent_bytes = 0;
always @(posedge clk) begin
    assume (!rst && !word_blocked && !ring_blocked && frames_valid);
    assume (frames_data[5:0] == (frames_data[1] ? 6'h32 : 6'h3c));
    sent_bytes <= commit ? 0 : sent_bytes + 4;
    if (commit) begin
        cover (selected && request && v4 && sent_bytes == 92 && !has_tag && |token);
        cover (selected && response && v4 && sent_bytes == 92 && !slot[10] && |token);
        cover (selected && response && v4 && sent_bytes == 112 && slot[10] && |token);
        cover (selected && response && v6 && sent_bytes == 112 && !slot[10] && |token);
        cover (selected && response && v6 && sent_bytes == 132 && slot[10] && |token);
        cover (datagram && !selected && source123 && !response && !request && sent_bytes == 92);
    end
end
`endif
endmodule
