// SPDX-License-Identifier: Apache-2.0
// Observe the generated sync engine from Sample through the step command.
// The synthetic clock never applies the command back to time_rw.
`timescale 1ns/1ps
module discipline_tb;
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
        .miss_data(18'd0), .miss_valid(1'b0), .step(step), .step_en(pulse)
    );

    localparam [127:0] IDS = 128'h5240abd8_6dbeb1cb_b0892425_52417c88;
    localparam [63:0] FAST = 64'd4194304, SLOW = 64'd8388608;
    localparam [31:0] EXTERNAL = 32'hc000027b;
    wire [452:0] stat = dut.filter.stats_data;
    wire [508:0] result = dut.selection.selected_data;
    wire [3:0] eligible = {dut.selection.el3, dut.selection.el2,
                         dut.selection.el1, dut.selection.el0};
    wire [3:0] present = {dut.selection.ok3, dut.selection.ok2,
                        dut.selection.ok1, dut.selection.ok0};

    integer negative, mode, pass, turn, i, inputs, stats, decisions, chosen, pulses;
    integer phase, first_valid, first_release, old_count;
    reg [1:0] peer;
    reg [31:0] rid;
    reg [63:0] bias, fresh;
    reg [3:0] refreshed;
    reg last_valid;
    // Negative control only. At the second closure all four histories
    // are populated. Hold the existing initialization bits through the
    // blocked transfers. Keep row invalidation in Selection untouched.
    always @(posedge clk) begin
        if (!rst && $test$plusargs("retain") && phase == 1 && pass == 1 && mode == 5
            && dut.filter.stats_valid && dut.filter.stats_ready) begin
            if (dut.filter.initialized !== 4'hf) $fatal(1, "invalid mutation precondition");
            force dut.filter.initialized = 4'hf;
            #1 release dut.filter.initialized;
        end
    end

    // phase 0: exact startup reproducer and positive controls
    //       1: blocked startup or loss of the previously healthy majority
    //       2: only slot zero has sent fresh samples
    //       3: all four slots send fresh samples
    //       4: establish the healthy chain before closing it
    always @(posedge clk) begin
        if (!rst && dut.filter.stats_valid) begin
            if (dut.filter.stats_ready !== 1 || stat[436:435] !== sample[363:362])
                $fatal(1, "bad PeerStat transfer at input %0d", inputs);
            stats = stats + 1;
            // Initially slot 3 was an independent reference. The other
            // histories (all four on pass 1) must no longer expose a former
            // minimum-delay measurement under a new reference.
            if ((phase == 2 || phase == 3) && (pass == 1 || stat[436:435] != 3)) begin
                if (stat[434] === 1'b1) begin
                    if (stat[433:370] !== 64'b0 || stat[369:306] !== SLOW ||
                        (stat[63:0] >= fresh) !== 1'b1)
                        $fatal(1, "stale PeerStat after release at input %0d slot %d", inputs, stat[436:435]);
                    refreshed[stat[436:435]] = 1;
                end else if (stat[434] !== 1'b0)
                    $fatal(1, "unknown PeerStat validity");
            end
        end
        if (!rst && dut.selection.selected_valid) begin
            decisions = decisions + 1;
            last_valid = result[492];
            if (dut.selection.selected_ready !== 1)
                $fatal(1, "blocked Selected transfer");
            if (phase == 2 && (eligible & (pass ? 4'b1110 : 4'b0110)) !== 0)
                $fatal(1, "old dependent eligible before its own update at input %0d", inputs);
            if (phase == 1 && (eligible & (pass ? 4'b1111 : 4'b0111)) !== 0)
                $fatal(1, "loop member eligible at input %0d, mask %b", inputs, eligible);
            if (result[492] === 1'b1) begin
                chosen = chosen + 1;
                if (phase == 0) begin
                    if (mode != 3 || decisions != 16 || result[491:426] !== {2'd0, bias})
                        $fatal(1, "bad startup decision %0d mode %0d", decisions, mode);
                end else begin
                    if (phase == 1 || (phase == 2 && !pass))
                        $fatal(1, "unexpected decision at input %0d phase %0d", inputs, phase);
                    if (result[489:426] !== 64'd0)
                        $fatal(1, "stale combined offset at input %0d", inputs);
                    if ((phase == 2 || phase == 3) && (pass || result[491:490] != 3)
                        && (result[191:128] !== SLOW || (result[63:0] >= fresh) !== 1'b1))
                        $fatal(1, "stale Selected after release at input %0d", inputs);
                    if (first_valid == 0) first_valid = decisions - first_release;
                end
            end else if (result[492] !== 1'b0)
                $fatal(1, "unknown decision validity");
        end
        if (!rst && pulse === 1'b1) begin
            pulses = pulses + 1;
            if (phase != 0 || mode != 3 || step !== {bias, 32'd0})
                $fatal(1, "unexpected step %h after input %0d", step, inputs);
        end else if (!rst && pulse !== 1'b0)
            $fatal(1, "unknown step enable");
    end

    task start;
        begin
            rst = 1;
            repeat (3) @(negedge clk);
            rst = 0;
            now = {32'd3900000000, 64'd0};
            inputs = 0;
            stats = 0;
            decisions = 0;
            chosen = 0;
            pulses = 0;
            bias = negative ? 64'hffffffff00000000 : 64'h0000000100000000;
        end
    endtask

    task offer(input [1:0] slot, input [31:0] reference_id,
               input [63:0] theta, input [63:0] delay_q32);
        begin
            sample = {16'd0, slot, theta, delay_q32, 64'd575,
                      now[95:32], 8'd2, 2'd0, reference_id, 32'd0, 32'd0};
            send = 1;
            inputs = inputs + 1;
            @(posedge clk);
            if (ready !== 1'b1) $fatal(1, "sample refused");
            @(negedge clk);
            send = 0;
            repeat (1250) @(negedge clk);
            if (stats != inputs || decisions != inputs)
                $fatal(1, "lost or repeated event %0d", inputs);
        end
    endtask

    task advance;
        now = now + {32'd2, 64'd0};
    endtask

    initial begin
        @(negedge clk);
        if (dut.selection.peer_ids !== IDS || dut.filter.peer_ids !== IDS ||
            dut.selection.n_en !== 4 || dut.filter.local_ids !== 96'h9e6f8000_76474715_c0a800fa)
            $fatal(1, "expected BoardFrance identities");
        $display("bias_s,case_id,pass,samples,stats,decisions,valid,step_en,first_valid_after_break");
        for (negative = 0; negative < 2; negative = negative + 1) begin
            phase = 0;
            for (mode = 0; mode < 4; mode = mode + 1) begin
                start();
                repeat (4) begin
                    for (i = 0; i < 4; i = i + 1) begin
                        peer = (i + 3) % 4;
                        case (peer)
                            3: rid = EXTERNAL;
                            0: rid = IDS[63:32];
                            1: rid = IDS[31:0];
                            2: rid = mode == 0 ? IDS[31:0] :
                                     mode == 1 ? IDS[95:64] : 32'hc0a800fa;
                        endcase
                        if (mode == 3 && peer != 3) rid = EXTERNAL + 1 + peer;
                        offer(peer, rid, peer == 3 ? 64'd0 : bias, FAST);
                    end
                    advance();
                end
                if (chosen != (mode == 3) || pulses != (mode == 3))
                    $fatal(1, "startup control failed");
                $display("%0d,%0d,0,%0d,%0d,%0d,%0d,%0d,0",
                    negative ? -1 : 1, mode, inputs, stats, decisions, chosen, pulses);
            end
            if (!$test$plusargs("startup_only"))
            for (mode = 4; mode <= 6; mode = mode + 1) begin
                start();
                for (pass = 0; pass <= 1; pass = pass + 1) begin
                    // First pass: 0 <-> 1, 2 follows 0 or 1, independent 3.
                    // Second pass: close a populated chain by switching
                    // only slot 0 back to 1. No independent slot remains.
                    phase = 1;
                    repeat (8) begin
                        offer(0, IDS[63:32], bias, FAST);
                        offer(1, IDS[31:0], bias, FAST);
                        offer(2, mode == 6 ? IDS[63:32] : IDS[31:0], bias, FAST);
                        offer(3, pass ? IDS[95:64] : EXTERNAL, pass ? bias : 64'd0, FAST);
                        advance();
                    end
                    if (chosen || pulses) $fatal(1, "loop admitted");
                    phase = 2;
                    fresh = now[95:32];
                    refreshed = 0;
                    first_release = decisions;
                    first_valid = 0;
                    repeat (5) begin
                        offer(0, EXTERNAL + 1, 64'd0, SLOW);
                        advance();
                    end
                    if (pass && !chosen) $fatal(1, "root did not recover");
                    old_count = chosen;
                    phase = 3;
                    repeat (8) begin
                        offer(0, EXTERNAL + 1, 64'd0, SLOW);
                        offer(1, mode == 4 ? EXTERNAL + 2 : IDS[31:0], 64'd0, SLOW);
                        offer(2, mode == 4 ? EXTERNAL + 3 :
                                  mode == 6 ? IDS[63:32] : IDS[31:0], 64'd0, SLOW);
                        offer(3, pass && mode != 4 ? IDS[95:64] : EXTERNAL, 64'd0, SLOW);
                        advance();
                    end
                    if (chosen == old_count || pulses || refreshed !== (pass ? 4'hf : 4'h7))
                        $fatal(1, "missing fresh decisions");
                    $display("%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d", negative ? -1 : 1,
                        mode, pass, inputs, stats, decisions, chosen, pulses, first_valid);
                    if (pass == 0) begin
                        phase = 4;
                        repeat (8) begin
                            offer(0, EXTERNAL + 1, 64'd0, SLOW);
                            offer(1, IDS[31:0], 64'd0, SLOW);
                            offer(2, mode == 6 ? IDS[63:32] : IDS[31:0], 64'd0, SLOW);
                            offer(3, IDS[95:64], 64'd0, SLOW);
                            advance();
                        end
                        if (present !== 4'hf || last_valid !== 1'b1)
                            $fatal(1, "healthy chain not established");
                        inputs = 0;
                        stats = 0;
                        decisions = 0;
                        chosen = 0;
                    end
                end
            end
        end
        $finish;
    end
endmodule
