// SPDX-License-Identifier: Apache-2.0
// An independent frame index and fixed Ethernet/IP/UDP offsets. No
// preconditions on the input stream. Only use T3 after all its words.
reg [5:0] index_ref = 0;
reg v4 = 0, v6 = 0, protocol = 0, port123 = 0, response = 0;
reg [63:0] t2_ref = 0, t3_ref = 0;
reg [15:0] udp_len = 0;
wire [31:0] word_ref = frames_data[37:6];
wire [5:0] base = v6 ? 15 : 10;       // mode and stratum
wire [5:0] t3_start = base + 10;          // high half of T3
wire classify = protocol && port123 && response && index_ref > t3_start;
wire marker = frames_data[5:2] == 12 && word_ref[0];
wire enough = index_ref >= t3_start + 3;
wire plain = udp_len == 56 && index_ref == t3_start + 3;
wire signed_body = udp_len == 76 && index_ref == t3_start + 8;
wire candidate = commit && marker && classify;
wire accepted = wr || rewind;

always @(posedge clk) begin
    if (rst || (accepted && frames_data[1])) begin
        index_ref <= 0;
        v4 <= 0;
        v6 <= 0;
        protocol <= 0;
        port123 <= 0;
        response <= 0;
        t2_ref <= 0;
        t3_ref <= 0;
        udp_len <= 0;
    end else if (wr) begin
        if (index_ref < 34) index_ref <= index_ref + 1;
        if (index_ref == 3) begin
            v4 <= word_ref[31:16] == 16'h0800;
            v6 <= word_ref[31:16] == 16'h86dd;
        end
        if (index_ref == 5)
            protocol <= (v4 && word_ref[7:0] == 17) || (v6 && word_ref[31:24] == 17);
        if (index_ref == base - 2 && (v4 || v6))
            port123 <= word_ref[15:0] == 123;
        if (index_ref == base - 1) udp_len <= word_ref[15:0];
        if (index_ref == base && (v4 || v6))
            response <= word_ref[10:8] == 4 && word_ref[7:0] != 0;
        if (index_ref == t3_start - 2) t2_ref[63:48] <= word_ref[15:0];
        if (index_ref == t3_start - 1) t2_ref[47:16] <= word_ref;
        if (index_ref == t3_start) begin
            t2_ref[15:0] <= word_ref[31:16];
            t3_ref[63:48] <= word_ref[15:0];
        end
        if (index_ref == t3_start + 1) t3_ref[47:16] <= word_ref;
        if (index_ref == t3_start + 2) t3_ref[15:0] <= word_ref[31:16];
    end
end
always @* begin
    assert(index_ref <= 34);
    assert(word_pos == (index_ref < 29 ? index_ref : 29));
    assert(v4 == ip4 && v6 == ip6 && !(v4 && v6));
    if (index_ref <= 3) assert(!v4 && !v6);
    assert(udp == protocol && ntp_source == port123 && response == ntp_reply);
    if (index_ref <= base) assert(!response);
    assert(!response || !ntp_request);
    assert((ntp && !ntp_request) == classify);
    assert(classic == (classify && marker));
    if (response) begin
        if (index_ref > t3_start - 2) assert(cookie_hi == t2_ref[63:48]);
        if (index_ref > t3_start - 1) assert(cookie_mid == t2_ref[47:16]);
        if (index_ref > t3_start) begin
            assert(cookie_lo == t2_ref[15:0]);
            assert(t3_hi == t3_ref[63:48]);
        end
        if (index_ref > t3_start + 1) assert(t3_mid == t3_ref[47:16]);
        if (enough) assert(t3_lo == t3_ref[15:0]);
    end
    if (commit && classify) assert(cookie_data[63:0] == t2_ref);
    if (commit && classify && enough) assert(timestamp == t3_ref);
    if (candidate && (plain || signed_body)) assert(enough && classic);
    if (rewind) assert(!commit);
end
// Only cover statements require this schedule. Offer one aborted IPv4
// frame (24 words) followed by a contiguous frame ending at step 57.
// The variable start accommodates each family, length and the malformed
// 22-word example. No assumptions in the safety or induction runs.
reg [5:0] tick_ref = 0;
reg linear = 1;
(* anyconst *) reg [5:0] first_cycle;
wire scheduled = tick_ref < 24 || tick_ref >= first_cycle;
always @(posedge clk) begin
    tick_ref <= tick_ref + 1;
    linear <= linear && !rst && !full && !cookie_full && first_cycle >= 24
        && frames_valid == scheduled && frames_data[1] == (tick_ref == 23)
        && (tick_ref != 23 || (frames_data[0] && v4 && classify))
        && (tick_ref != 22 || word_ref[31:16] == 16'hbeef);
end
always @* if (!rst && linear && tick_ref == 57) begin
    cover(candidate && v4 && plain && t2_ref != t3_ref && t3_ref[63]);
    cover(candidate && v6 && plain && t2_ref != t3_ref && t3_ref[0]);
    cover(candidate && v4 && signed_body && t2_ref != t3_ref && t3_ref[63]);
    cover(candidate && v6 && signed_body && t2_ref != t3_ref && t3_ref[0]);
    cover(rewind && classify && marker && enough && !commit);
    cover(commit && classify && plain && !marker && !classic);
    // A malformed frame, outside the fixed-length server contract.
    cover(candidate && !enough && timestamp[15:0] == 16'hbeef && timestamp != t3_ref);
end
endmodule
