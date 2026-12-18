// SPDX-License-Identifier: Apache-2.0
// Driven by tools/mixed/check_server_cmac.py with public test vectors.
module ntp_server_cmac_tb;
    reg clk = 0, rst = 1, meta_valid = 0, word_valid = 0;
    always #10 clk = ~clk;
    reg [543:0] requests [0:3];
    reg [37:0] word_data;
    reg [63:0] t2 = 0;
    reg [127:0] completion = 0;
    reg [11:0] tag = 0;
    wire meta_ready, word_ready, reply_valid;
    wire [37:0] reply_data;
    wire [416:0] meta = {1'b0, 128'hc0000201, 128'hc0000202, 16'd30123,
                         16'd123, 16'd68, 48'h020000000001, t2};
    arty_top_core_server dut (
        .rst_net(rst), .clk_net(clk), .rst(rst),
        .meta4_data(meta), .meta4_valid(meta_valid), .meta4_ready(meta_ready),
        .req4_data(word_data), .req4_valid(word_valid), .req4_ready(word_ready),
        .meta6_data(417'b0), .meta6_valid(1'b0),
        .req6_data(38'b0), .req6_valid(1'b0),
        .time_rw({t2, 32'b0}), .synced(1'b1), .stratum(8'd2),
        .ref_id(32'hc0000203), .ref_id6(32'b0), .ref_ts(64'b0),
        .root_delay(32'b0), .root_disp(32'b0), .precision(8'he8),
        .tx_latency(64'd1000), .rate_limit(16'd0), .kod_enable(1'b0),
        .hash_key(64'd1), .leak(16'd0), .tx_stamp(completion), .stamp_tag(tag),
        .reply_meta_ready(1'b1), .reply_ready(1'b1),
        .reply_valid(reply_valid), .reply_data(reply_data)
    );
    integer packet, i, cycles;
    always @(posedge clk) begin
        if (dut.aes_run) cycles = cycles + 1;
        if (!rst && packet == 0 && reply_valid) $fatal(1, "bad MAC received a reply");
    end
    initial begin
        $readmemh("requests.hex", requests);
        repeat (4) @(negedge clk);
        rst = 0;
        // A reset clears one xleave cache slot per cycle. Exercise both
        // immediate service during the sweep and a fully initialized cache.
        if (!$test$plusargs("cold")) repeat (2048) @(negedge clk);
        for (packet = 0; packet < 4; packet = packet + 1) begin
            if (dut.xl_initializing !== $test$plusargs("cold"))
                $fatal(1, "unexpected cache initialization state for packet %0d", packet);
            cycles = 0;
            t2 = 64'h1000_0000_0000_0000 + (64'h100000000 * packet);
            meta_valid = 1;
            do @(posedge clk); while (!meta_ready);
            @(negedge clk);
            meta_valid = 0;
            word_valid = 1;
            for (i = 0; i < 17; i = i + 1) begin
                word_data = {requests[packet][543-i*32 -: 32], 4'hf, i == 16, 1'b0};
                do @(posedge clk); while (!word_ready);
                @(negedge clk);
            end
            word_valid = 0;
            if (packet == 0) begin
                repeat (300) @(negedge clk);
                if (cycles != 120) $fatal(1, "verify took %0d cycles", cycles);
            end else begin
                $write("REPLY ");
                for (i = 0; i < 17; i = i + 1) begin
                    do @(posedge clk); while (!reply_valid);
                    if (reply_data[5:0] !== {4'hf, i == 16, 1'b0}) $fatal(1, "malformed word");
                    $write("%08x", reply_data[37:6]);
                end
                $display("");
                @(negedge clk);
                if (cycles != 240) $fatal(1, "verify + sign took %0d cycles", cycles);
                completion = {t2, t2 + 64'd321};
                tag = (packet == 2) ? 12'hfff : 12'hc00;
                @(negedge clk);
                tag = 0;
            end
        end
        $finish;
    end
    initial #100000 $fatal(1, "server timeout");
endmodule
