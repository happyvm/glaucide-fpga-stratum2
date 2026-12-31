// SPDX-License-Identifier: Apache-2.0
// Direct channel harness, adapted from rtl/hdl/tests/ntp_{client,server}_cmac_tb.sv.
// Each pair consists of a rejection and a valid exchange without intervening reset.
module matrix;
    localparam [63:0] T1 = 64'hec00000000000000;
    localparam [127:0] PEER4 = 128'hc0000263, PEER6 = 128'h20010db8000000000000000000000099;
    reg clk=0, rst=1, v6=0, mv=0, dv=0;
    always #10 clk = ~clk;
    reg [15:0] length;
    reg [37:0] beat;
    wire mready, dready;
    integer file, index, family, accepted, verify, i, cycles, events, n;
    reg [31:0] value;

`ifdef CLIENT
    reg [63:0] now, entropy;
    reg [15:0] port;
    reg allow=1, stamp=0;
    reg [543:0] request;
    wire [127:0] req4;
    wire [351:0] req6;
    wire [37:0] p4, p6;
    wire q4v, q6v, p4v, p6v, sample_valid, miss_valid;
    wire [`SAMPLE_BITS-1:0] sample;
    wire [37:0] data = v6 ? p6 : p4;
    wire [432:0] meta = {v6, (v6 ? PEER6 : PEER4), 128'd0, 16'd123, port,
                         length, 48'd1, T1 + 64'h30000, 16'b0};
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
        .arp_rsp_valid(1'b1), .arp_rsp_data({1'b1, 48'd1}), .nd_rsp_valid(1'b1), .nd_rsp_data({1'b1, 48'd1}),
        .req4_ready(1'b1), .req4_data(req4), .req4_valid(q4v),
        .req6_ready(1'b1), .req6_data(req6), .req6_valid(q6v),
        .pay4_ready(allow), .pay4_data(p4), .pay4_valid(p4v),
        .pay6_ready(allow), .pay6_data(p6), .pay6_valid(p6v),
        .meta_data(meta), .meta_valid(mv), .meta_ready(mready),
        .rep_data(beat), .rep_valid(dv), .rep_ready(dready),
        .samples_ready(1'b1), .samples_valid(sample_valid), .samples_data(sample),
        .miss_ready(1'b1), .miss_valid(miss_valid)
    );
    // Preserve the TX stall across the two nonce words of the original bench.
    task start_poll;
        begin
            rst=1;
            now = v6 ? T1 - 64'h100000000 : T1;
            entropy=64'h13579bdf8246aace;
            repeat (4) @(negedge clk);
            rst=0;
            if (v6) begin repeat (100) @(negedge clk); now=T1; end
            do @(posedge clk); while (!(q4v || q6v));
            port = v6 ? req6[47:32] : req4[47:32];
            for (i=0; i<17; i=i+1) begin
                do @(posedge clk); while (!(p4v || p6v));
                if (data[5:0] !== {4'hf, i==16, 1'b0}) $fatal(1, "bad request flags");
                request[543-32*i-:32] = data[37:6];
                @(negedge clk);
                if (i==10) begin
                    allow=0; entropy=~entropy; now=T1+64'h1000;
                    repeat (17) @(negedge clk);
                    allow=1;
                end
            end
            $display("TX %0d %h", index, request);
            stamp=1; @(negedge clk); stamp=0;
        end
    endtask
    always @(posedge clk) if (!rst) begin
        if (miss_valid || (v6 ? q4v || p4v : q6v || p6v)) $fatal(1, "unexpected poll or miss");
        if (sample_valid) begin
            if (!accepted || sample[363:362] !== family[1:0] || sample[361:298] !== 0 ||
                sample[297:234] !== 64'h20000 || sample[169:106] !== T1 + 64'h30000)
                $fatal(1, "case %0d: unexpected or wrong sample", index);
            events=events+1;
        end
    end
`else
    wire meta4_ready, meta6_ready, word4_ready, word6_ready, reply_valid, reply_meta_valid;
    wire [352:0] reply_meta;
    wire [37:0] reply_data;
    assign mready = v6 ? meta6_ready : meta4_ready;
    assign dready = v6 ? word6_ready : word4_ready;
    wire [432:0] meta = {v6, 128'hc0000201, 128'hc0000202, 16'd30123,
                         16'd123, length, 48'h020000000001, T1, 16'b0};
    arty_top_core_server dut (
        .rst_net(rst), .clk_net(clk), .rst(rst),
        .meta4_data(meta), .meta4_valid(mv && !v6), .meta4_ready(meta4_ready),
        .req4_data(beat), .req4_valid(dv && !v6), .req4_ready(word4_ready),
        .meta6_data(meta), .meta6_valid(mv && v6), .meta6_ready(meta6_ready),
        .req6_data(beat), .req6_valid(dv && v6), .req6_ready(word6_ready),
        .time_rw({T1, 32'b0}), .synced(1'b1), .stratum(8'd2),
        .ref_id(32'hc0000203), .ref_id6(32'b0), .ref_ts(64'b0),
        .root_delay(32'b0), .root_disp(32'b0), .precision(8'he8),
        .tx_latency(64'd1000), .rate_limit(16'd0), .kod_enable(1'b0),
        .hash_key(64'd1), .leak(16'd0), .tx_stamp(128'd0), .stamp_tag(12'd0),
        .reply_meta_ready(1'b1), .reply_ready(1'b1),
        .reply_meta_valid(reply_meta_valid), .reply_meta_data(reply_meta),
        .reply_valid(reply_valid), .reply_data(reply_data)
    );
    integer words;
    reg [543:0] reply;
    always @(posedge clk) if (!rst) begin
        if (reply_meta_valid) begin
            if (!accepted || reply_meta[352] !== v6 || reply_meta[15:0] !== 16'd68)
                $fatal(1, "case %0d: unexpected reply metadata", index);
            events=events+1;
        end
        if (reply_valid) begin
            if (!accepted || events != 1 || reply_data[5:0] !== {4'hf, words==16, 1'b0})
                $fatal(1, "case %0d: unexpected reply word", index);
            reply[543-32*words-:32] = reply_data[37:6];
            words=words+1;
            if (words==17) $display("TX %0d %h", index, reply);
        end
    end
`endif

    always @(posedge clk) if (!rst && dut.aes_run) cycles=cycles+1;
    initial begin
        file=$fopen("packets.hex", "r");
        if (!file || $fscanf(file,"%d",n)!=1) $fatal(1,"no stimuli");
        repeat (4) @(negedge clk);
`ifndef CLIENT
        rst=0;
        repeat (2048) @(negedge clk);
`endif
        for (index=0; index<n; index=index+1) begin
            if ($fscanf(file,"%d%d%d%d",family,accepted,verify,length)!=4) $fatal(1,"missing case");
            v6=family[0];
            events=0;
`ifdef CLIENT
            if (!accepted) start_poll();
`else
            words=0;
`endif
            cycles=0;
            mv=1;
            do @(posedge clk); while (!mready);
            @(negedge clk); mv=0;
            for (i=0; i<length/4; i=i+1) begin
                if ($fscanf(file,"%h",value)!=1) $fatal(1,"missing word");
                beat={value, 4'hf, i==length/4-1, 1'b0};
                dv=1;
                do @(posedge clk); while (!dready);
                @(negedge clk); dv=0; beat='x;
                if (i==6) repeat (9) @(negedge clk);
            end
            // Include the complete verification, signing and reply window.
`ifdef CLIENT
            repeat (verify+32) @(negedge clk);
`else
            repeat (verify+(accepted ? 220 : 32)) @(negedge clk);
            if (words!=17*accepted) $fatal(1,"case %0d: got %0d words",index,words);
            verify=verify+120*accepted;
`endif
            if (events!=accepted || cycles!=verify)
                $fatal(1,"case %0d: events %0d/%0d, AES cycles %0d/%0d",index,events,accepted,cycles,verify);
        end
        $display("PASS %0d",n);
        $finish;
    end
    initial begin
        repeat (10000000) @(posedge clk);
        $fatal(1, "timeout in case %0d", index);
    end
endmodule
