// SPDX-License-Identifier: Apache-2.0
// OpenSSL vectors from tools/mixed/check_client_cmac.py. The request loses
// its TX grant for 17 cycles just after the high word of its transmit nonce.
module ntp_client_cmac_tb;
    localparam [63:0] T1 = 64'hec00000000000000;
    localparam [127:0] PEER4 = 128'hc0000263, PEER6 = 128'h20010db8000000000000000000000099;
    reg clk=0, rst=1, v6=0, allow=1, stamp=0, mv=0, dv=0;
    always #10 clk = ~clk;
    reg [63:0] now, entropy;
    reg [15:0] port;
    reg [671:0] packets [0:7];
    reg [543:0] request;
    reg [37:0] beat;
    wire [127:0] req4;
    wire [351:0] req6;
    wire [37:0] p4, p6;
    wire mready, dready, q4v, q6v, p4v, p6v, sample_valid, miss_valid;
    wire [379:0] sample;
    wire [37:0] data = v6 ? p6 : p4;
    wire [432:0] meta = {v6, (v6 ? PEER6 : PEER4), 128'd0, 16'd123, port,
                         16'd84, 48'd1, T1 + 64'h30000, 16'b0};
    arty_top_core_client dut (
        .clk_net(clk), .rst_net(rst), .rst(rst),
        .up0_addr(PEER4), .up0_en(!v6), .up0_v6(1'b0),
        .up1_addr(PEER6), .up1_en(v6), .up1_v6(1'b1),
        .up2_addr(128'd0), .up2_en(1'b0), .up2_v6(1'b0),
        .up3_addr(128'd0), .up3_en(1'b0), .up3_v6(1'b0),
        .local_ip4(32'hc0000201), .netmask(32'hffffff00), .gateway(32'd0),
        .local_ll(128'hfe800000000000000000000000000001), .gateway6(128'd0),
        .local_gua(128'h20010db8000000000000000000000001), .gua_valid(1'b1), .local_mac(48'd2),
        .poll_log2(8'd4), .precision(8'he8), .tx_latency4(64'd0), .tx_latency6(64'd0),
        .time_rw({now, 32'd0}), .rnd(entropy), .tx_stamp({request[223:160], T1}), .stamp_present(stamp),
        .arp_lookup_ready(1'b1), .arp_resolve_ready(1'b1), .nd_lookup_ready(1'b1), .nd_resolve_ready(1'b1),
        .arp_rsp_valid(1'b1), .arp_rsp_data({1'b1, 48'd1}), .nd_rsp_valid(1'b1), .nd_rsp_data({1'b1, 48'd1, 1'b1}),
        .req4_ready(1'b1), .req4_data(req4), .req4_valid(q4v),
        .req6_ready(1'b1), .req6_data(req6), .req6_valid(q6v),
        .pay4_ready(allow), .pay4_data(p4), .pay4_valid(p4v),
        .pay6_ready(allow), .pay6_data(p6), .pay6_valid(p6v),
        .meta_data(meta), .meta_valid(mv), .meta_ready(mready),
        .rep_data(beat), .rep_valid(dv), .rep_ready(dready),
        .samples_ready(1'b1), .samples_valid(sample_valid), .samples_data(sample),
        .miss_ready(1'b1), .miss_valid(miss_valid)
    );
    integer family, i, j, replies, samples;
    always @(posedge clk) if (!rst) begin
        if (miss_valid || (v6 ? q4v || p4v : q6v || p6v)) $fatal(1, "unexpected transaction");
        if (sample_valid) begin
            // Sample = {epoch, slot, offset, delay, dispersion, T4, metadata}.
            if (replies != 3 || sample[363:362] !== family[1:0] ||
                sample[361:298] !== 0 || sample[297:234] !== 64'h20000 ||
                sample[169:106] !== T1 + 64'h30000) $fatal(1, "wrong sample %h", sample);
            samples = samples + 1;
        end
    end
    initial begin
        $readmemh("packets.hex", packets);
        for (family=0; family<2; family=family+1) begin
            rst=1; v6=family[0]; samples=0; replies=0;
            now = v6 ? T1 - 64'h100000000 : T1;
            entropy=64'h13579bdf8246aace;
            repeat (4) @(negedge clk);
            rst=0;
            // Slot 1 is staggered by a quarter of a second.
            if (v6) begin repeat (100) @(negedge clk); now=T1; end
            do @(posedge clk); while (!(q4v || q6v));
            port = v6 ? req6[47:32] : req4[47:32];
            for (i=0; i<17; i=i+1) begin
                do @(posedge clk); while (!(p4v || p6v));
                if (data[5:0] !== {4'hf, i==16, 1'b0}) $fatal(1, "word flags %0d", i);
                request[543-32*i-:32] = data[37:6];
                @(negedge clk);
                if (i==10) begin
                    allow=0; entropy=~entropy; now=T1+64'h1000;
                    repeat (17) @(negedge clk);
                    allow=1;
                end
            end
            if (request !== packets[4*family][543:0]) $fatal(1, "bad signed request %h", request);
            stamp=1; @(negedge clk); stamp=0;
            for (replies=1; replies<=3; replies=replies+1) begin
                mv=1;
                do @(posedge clk); while (!mready);
                @(negedge clk); mv=0;
                for (j=0; j<21; j=j+1) begin
                    beat = {packets[4*family+replies][671-32*j-:32], 4'hf, j==20, 1'b0};
                    dv=1;
                    do @(posedge clk); while (!dready);
                    @(negedge clk); dv=0; beat='x;
                    if (j==6) repeat (9) @(negedge clk);
                end
                repeat (240) @(negedge clk);
            end
            if (samples != 1) $fatal(1, "samples=%0d", samples);
        end
        $display("PASS client OpenSSL CMAC: IPv4/IPv6, stalled nonce, wrong origins, signed extension");
        $finish;
    end
    initial #200000 $fatal(1, "client timeout");
endmodule
