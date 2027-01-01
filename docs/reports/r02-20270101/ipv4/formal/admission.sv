// SPDX-License-Identifier: Apache-2.0
// One 28-octet local IPv4 datagram, no options, bounded stalls at both output channels.
module admission(input clk);
    (* anyconst *) reg [31:0] src, dst;
    (* anyconst *) reg [5:0] prefix;
    (* anyconst *) reg [7:0] ttl;
    (* anyconst *) reg udp;
    (* anyconst *) reg [15:0] check;
    wire [31:0] mask = 32'hffff_ffff << (32 - prefix);
    wire [7:0] proto = udp ? 8'd17 : 8'd1;
    wire [19:0] sum = 20'h4500 + 20'd28 + 16'h4000 + {ttl,proto} + check
                    + src[31:16] + src[15:0] + dst[31:16] + dst[15:0];
    wire sum_ok = {1'b0,sum[15:0]} + sum[19:16] == 17'h0ffff;
    always @* assume(prefix <= 32);

    // Independent mask oracle: compare network IDs, then inspect the host bits.
    wire broadcast = prefix <= 30 && (src & mask) == (dst & mask) && &(src | mask);
    wire individual = src[31:24] > 0 && src[31:24] != 127 && src[31:24] < 224 && src != dst;
    wire accept = individual && !broadcast && sum_ok;
    reg [4:0] age = 0;
    wire rst = age == 0;
    reg [2:0] index = 0;
    reg em_done = 0, meta = 0;
    reg [1:0] count = 0;
    reg [31:0] word;
    always @* case (index)
        0: word = 32'h4500_001c;
        1: word = 32'h0000_4000;
        2: word = {ttl,proto,check};
        3: word = src;
        4: word = dst;
        5: word = 32'h0123_4567;
        default: word = 32'h89ab_cdef;
    endcase
    (* anyseq *) reg [3:0] grant;
    wire [3:0] ready = age < 13 ? grant : 4'hf;
    wire em_ready, words_ready, im, um, iw, uw;
    wire [223:0] im_data, um_data;
    wire [37:0] iw_data, uw_data;
    localparam [47:0] MAC = 48'h0200_0000_0002;
    ipv4_rx dut(
        .clk(clk), .rst(rst), .ip(dst), .netmask(mask),
        .em_data({48'h0200_0000_0001,MAC,16'h0800,1'b0,64'd9,16'd3}),
        .em_valid(!rst && !em_done), .em_ready(em_ready),
        .words_data({word,4'hf,index == 6,1'b0}),
        .words_valid(!rst && index < 7), .words_ready(words_ready),
        .im_data(im_data), .im_valid(im), .im_ready(ready[0]),
        .um_data(um_data), .um_valid(um), .um_ready(ready[1]),
        .iw_data(iw_data), .iw_valid(iw), .iw_ready(ready[2]),
        .uw_data(uw_data), .uw_valid(uw), .uw_ready(ready[3])
    );
    always @(posedge clk) begin
        age <= age + 1;
        if (words_ready) index <= index + 1;
        if (em_ready) em_done <= 1;
        if (im || um) begin
            assert(accept && !meta && im == !udp && um == udp);
            assert((udp ? um_data : im_data) == {src,dst,proto,16'd8,MAC,ttl,64'd9,16'd3});
            meta <= 1;
        end
        if (iw || uw) begin
            assert(accept && count < 2 && iw == !udp && uw == udp);
            assert((udp ? uw_data : iw_data) ==
                   {count == 0 ? 32'h0123_4567 : 32'h89ab_cdef,4'hf,count == 1,1'b0});
            count <= count + 1;
        end
        if (age == 20) begin
            assert(index == 7 && em_done);
            assert(meta == accept && count == (accept ? 2 : 0));
        end
        if (age == 20 && dst == 32'hc000_0202 && src[31:16] == 16'hc000) begin
            cover(meta && count == 2 && !udp && ttl == 0 && prefix == 24);
            cover(meta && count == 2 && udp && ttl == 0 && prefix == 24);
            cover(meta && count == 2 && udp && ttl == 1 && prefix == 24);
            cover(!meta && !count && em_done && broadcast && individual && sum_ok && !udp && prefix == 24);
            cover(!meta && !count && em_done && broadcast && individual && sum_ok && udp && prefix == 25);
            cover(meta && count == 2 && udp && prefix == 24 && src[7:0] == 255);
            cover(meta && count == 2 && udp && prefix == 31 && src == (dst | 1));
            cover(meta && count == 2 && udp && prefix == 32);
            cover(meta && count == 2 && udp && prefix == 23 && src[7:0] == 255
                  && (src & mask) == (dst & mask));
            cover(!meta && !count && em_done && broadcast && individual && sum_ok && prefix == 30);
            cover(meta && count == 2 && !udp && ttl == 1 && prefix == 0);
            cover(!meta && !count && em_done && individual && !broadcast && !sum_ok && ttl == 0);
        end
    end
endmodule
