// SPDX-License-Identifier: Apache-2.0
// Reproduce the original startup decision, including the filter and servo.
// The clock command is observed here. No clock feedback is connected.
`timescale 1ns/1ps
module loop_tb;
    reg clk = 0, rst = 1, send = 0;
    always #20 clk = ~clk;
    reg [95:0] now = 0;
    reg [379:0] sample = 0;
    wire ready, pulse;
    wire [95:0] step;
    arty_top_core_sync_engine dut (
        .clk_sync(clk), .rst_sync(rst), .rst(rst),
        .time_rw(now), .precision(8'he8), .poll_log2(8'd6),
        .samples_data(sample), .samples_valid(send), .samples_ready(ready),
        .miss_data(2'd0), .miss_valid(1'b0), .step(step), .step_en(pulse)
    );

    localparam [127:0] IDS = 128'h5240abd8_6dbeb1cb_b0892425_52417c88;
    integer negative, mode, round_no, i, decisions, chosen, pulses;
    reg [1:0] peer;
    reg [31:0] rid;
    reg [63:0] bias;
    always @(posedge clk) begin
        if (!rst && dut.sel_tx_valid) begin
            decisions = decisions + 1;
            if (dut.sel_tx_data[492] === 1'b1) begin
                chosen = chosen + 1;
                if (decisions != 16 || dut.sel_tx_data[491:426] !== {2'd0, bias})
                    $fatal(1, "unexpected choice at decision %0d", decisions);
            end else if (dut.sel_tx_data[492] !== 1'b0)
                $fatal(1, "unknown validity");
        end
        if (!rst && pulse === 1'b1) begin
            pulses = pulses + 1;
            if (step !== {bias, 32'd0}) $fatal(1, "wrong step %h", step);
        end else if (!rst && pulse !== 1'b0)
            $fatal(1, "unknown step enable");
    end

    initial begin
        @(negedge clk);
        if (dut.selection_tie7 !== IDS || dut.filter_tie5 !== IDS ||
            dut.selection_tie6 !== 4 || dut.filter_tie4 !== 96'h9e6f8000_76474715_c0a800fa)
            $fatal(1, "expected BoardFrance identities");
        $display("bias_s,mode,samples,decisions,valid,step_en");
        for (negative = 0; negative < 2; negative = negative + 1)
            for (mode = 0; mode < 3; mode = mode + 1) begin
                rst = 1;
                repeat (3) @(negedge clk);
                rst = 0;
                decisions = 0;
                chosen = 0;
                pulses = 0;
                bias = negative ? 64'hffffffff00000000 : 64'h0000000100000000;
                for (round_no = 0; round_no < 4; round_no = round_no + 1) begin
                    now = {32'd3900000000 + 32'd2 * round_no, 64'd0};
                    // Report the independent source first in every round.
                    for (i = 0; i < 4; i = i + 1) begin
                        peer = (i + 3) % 4;
                        case (peer)
                            3: rid = 32'hc000027b;
                            0: rid = IDS[63:32];
                            1: rid = IDS[31:0];
                            2: rid = mode == 0 ? IDS[31:0] :
                                     mode == 1 ? IDS[95:64] : 32'hc0a800fa;
                        endcase
                        sample = {16'd0, peer, (peer == 3 ? 64'd0 : bias),
                                  64'd4194304, 64'd575, now[95:32], 8'd2,
                                  2'd0, rid, 32'd0, 32'd0};
                        send = 1;
                        @(posedge clk);
                        if (ready !== 1'b1) $fatal(1, "sample refused");
                        @(negedge clk);
                        send = 0;
                        repeat (1250) @(negedge clk);
                        if (decisions != 4 * round_no + i + 1) $fatal(1, "lost sample");
                    end
                end
                $display("%0d,%0d,16,%0d,%0d,%0d", negative ? -1 : 1, mode, decisions, chosen, pulses);
                if (chosen != (mode == 0) || pulses != (mode == 0))
                    $fatal(1, "unexpected loop characterization");
            end
        $finish;
    end
endmodule
