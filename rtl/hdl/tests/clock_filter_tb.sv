// SPDX-License-Identifier: Apache-2.0
// Replay the four-peer golden trace against the split-clock filter, including
// output stalls longer than the worst-case computation.
module clock_filter_tb;
    reg clk = 0, rst = 1, sample_valid = 0, miss_valid = 0, ready = 0;
    always #20 clk = ~clk;
    reg [379:0] sample;
    reg [1:0] peer, leap, input_peer;
    reg valid;
    reg [63:0] offset, delay_q32, disp, jitter, t4;
    reg [7:0] reach, stratum;
    reg [31:0] ref_id, root_delay, root_disp;
    reg [452:0] expected;
    wire [485:0] actual;
    reg [63:0] latest_offset, latest_t4;
    wire [64:0] gap = {latest_offset[63],latest_offset} - {offset[63],offset};
    wire [64:0] distance = gap[64] ? -gap : gap;
    integer witnesses = 0;
    wire sample_ready, miss_ready, actual_valid;
    arty_top_core_sync_engine_filter dut (
        .clk_sync(clk), .rst_sync(rst), .rst(rst),
        .samples_valid(sample_valid), .samples_ready(sample_ready), .samples_data(sample),
        .miss_valid(miss_valid), .miss_ready(miss_ready), .miss_data({1'b0, 16'h4005, input_peer}),
        .local_ids(96'h9e6f8000_76474715_c000020a), .peer_ids(128'hcb007107_c6336404_b70a6091_c0000263),
        .stats_valid(actual_valid), .stats_data(actual), .stats_ready(ready)
    );
    reg [4095:0] line;
    reg [79:0] kind;
    integer fd, fields, events=0, cycles, longest=0;
    initial begin
        fd = $fopen("tools/golden/ntpclient/vectors/filter.txt", "r");
        if (!fd) $fatal(1, "filter vectors unavailable");
        repeat (3) @(negedge clk);
        rst = 0;
        while ($fgets(line, fd)) begin
            if ($sscanf(line, "%s", kind) == 1 && kind != "#") begin
                if (kind == "sample") begin
                    fields = $sscanf(line, "sample %d 0x%h 0x%h 0x%h 0x%h %d %d 0x%h 0x%h 0x%h",
                                     input_peer, offset, delay_q32, disp, t4, stratum, leap,
                                     ref_id, root_delay, root_disp);
                    if (fields != 10) $fatal(1, "bad sample %0d", events);
                    sample = {16'h4005, input_peer, offset, delay_q32, disp, t4, stratum, leap,
                              ref_id, root_delay, root_disp};
                    latest_offset = offset;
                    latest_t4 = t4;
                    sample_valid = 1;
                    fields = $sscanf(line, "sample %*d %*s %*s %*s %*s %*d %*d %*s %*s %*s -> %d %d 0x%h 0x%h 0x%h 0x%h %d %d %d 0x%h 0x%h 0x%h 0x%h",
                                     peer, valid, offset, delay_q32, disp, jitter, reach, stratum, leap,
                                     ref_id, root_delay, root_disp, t4);
                end else if (kind == "miss") begin
                    miss_valid = 1;
                    fields = $sscanf(line, "miss %d -> %d %d 0x%h 0x%h 0x%h 0x%h %d %d %d 0x%h 0x%h 0x%h 0x%h",
                                     input_peer, peer, valid, offset, delay_q32, disp, jitter, reach,
                                     stratum, leap, ref_id, root_delay, root_disp, t4) - 1;
                end else $fatal(1, "bad event %0d", events);
                if (fields != 13) $fatal(1, "bad expected result %0d", events);
                expected = {16'h4005, peer, valid, offset, delay_q32, disp, jitter, reach, stratum,
                            leap, ref_id, root_delay, root_disp, t4};
                @(posedge clk);
                if (sample_ready !== sample_valid || miss_ready !== miss_valid)
                    $fatal(1, "input refused %0d", events);
                @(negedge clk);
                sample_valid = 0; miss_valid = 0; input_peer = 'x; sample = 'x;
                if (events % 11 == 0) repeat (660) @(negedge clk);
                ready = 1; cycles = 0;
                do begin
                    @(posedge clk);
                    cycles = cycles + 1;
                    if (cycles > 640) $fatal(1, "timeout %0d", events);
                end while (actual_valid !== 1);
                if (actual[452:0] !== expected)
                    $fatal(1, "event %0d got %h want %h", events, actual, expected);
                if (actual[485] === 1'bx)
                    $fatal(1, "unknown witness at event %0d", events);
                if (actual[485]) begin
                    if (kind != "sample" || !valid || actual[484:453] !== latest_t4[63:32]
                            || distance > 34359738)
                        $fatal(1, "invalid corroboration at event %0d", events);
                    witnesses = witnesses + 1;
                end
                if (cycles > longest) longest = cycles;
                @(negedge clk);
                ready = 0; events = events + 1;
            end
        end
        $fclose(fd);
        if (witnesses == 0 || witnesses == events) $fatal(1, "missing witness contrast");
        if (events < 1100) $fatal(1, "incomplete filter vectors");
        $display("PASS filter: %0d events, longest wait after ready %0d cycles", events, longest);
        $finish;
    end
endmodule
