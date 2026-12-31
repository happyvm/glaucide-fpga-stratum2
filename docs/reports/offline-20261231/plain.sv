// SPDX-License-Identifier: Apache-2.0
// Reach both admissions and a silent decision from the real zero quota image.
module plain;
    reg clk = 0, rst = 1, header = 0, beat = 0;
    reg [432:0] meta = 0;
    reg [37:0] word_in = 0;
    wire head_ready, beat_ready, sending;
    wire [37:0] reply;
    integer i, index = 0, stage = 0, decisions = 0;
    always #5 clk = !clk;
    ntp_server dut(.clk(clk), .rst(rst),
        .meta4_data(meta), .meta4_valid(header), .meta4_ready(head_ready),
        .req4_data(word_in), .req4_valid(beat), .req4_ready(beat_ready),
        .meta6_data(433'd0), .meta6_valid(1'b0), .req6_data(38'd0), .req6_valid(1'b0),
        .time_rw({32'd42,64'd0}), .synced(1'b1), .stratum(8'd2),
        .ref_id(32'd1), .ref_id6(32'd1), .ref_ts(64'd1), .root_delay(32'd0),
        .root_disp(32'd0), .precision(8'hee), .tx_latency(64'd0), .rate_limit(16'd1),
        .kod_enable(1'b1), .hash_key(64'd0), .leak(16'd0), .tx_stamp(128'd0),
        .stamp_tag(12'd0), .reply_meta_ready(1'b1), .reply_ready(1'b1),
        .reply_valid(sending), .reply_data(reply));
    always @(posedge clk) if (!rst) begin
        if (dut.done) begin
            if ({dut.go_n,dut.go_k} !== (stage == 0 ? 2'b10 : stage == 1 ? 2'b01 : 2'b00))
                $fatal(1,"decision");
            decisions = decisions + 1;
        end
        if (sending) begin
            if (stage == 2 || reply[5:0] !== {4'hf,index == 11,1'b0}) $fatal(1,"framing");
            if (index == 0 && reply[29:22] !== (stage == 0 ? 8'd2 : 8'd0)) $fatal(1,"stratum");
            if (index == 3 && stage == 1 && reply[37:6] !== 32'h52415445) $fatal(1,"RATE");
            index = index + 1;
        end
    end
    initial begin
        meta[175:160] = 123;
        meta[143:128] = 48;
        repeat (3) @(negedge clk);
        rst = 0;
        for (stage=0; stage<3; stage=stage+1) begin
            index = 0;
            header = 1;
            @(posedge clk);
            if (!head_ready) $fatal(1,"metadata");
            @(negedge clk);
            header = 0;
            beat = 1;
            for (i=0; i<12; i=i+1) begin
                word_in = {i == 0 && stage != 2 ? 32'h23000000 : 32'd0,4'hf,i == 11,1'b0};
                @(posedge clk);
                if (!beat_ready) $fatal(1,"beat");
                @(negedge clk);
            end
            beat = 0;
            repeat (40) @(negedge clk);
            if (index != (stage == 2 ? 0 : 12) || decisions != stage+1 || !dut.is_idle)
                $fatal(1,"terminal");
        end
        $display("PASS normal, RATE and silent from zero");
        $finish;
    end
endmodule
