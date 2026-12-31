// SPDX-License-Identifier: Apache-2.0
// Run at repository root against the split-clock arty_top.v. Reset between
// scenarios without clearing the DUT's peer memories or reloading the design.
module selection_tb;
    reg clk = 0, rst = 1, stats_valid = 0, selected_ready = 0;
    always #20 clk = ~clk;
    reg [63:0] now;
    reg [2:0] n_en;
    reg [1:0] peer, leap;
    reg valid;
    reg [63:0] offset, delay_q32, disp, jitter, t4, distance;
    reg [7:0] reach, stratum;
    reg [31:0] ref_id, root_delay, root_disp;
    reg [452:0] stats;
    reg [508:0] expected;
    wire [508:0] selected;
    wire stats_ready, selected_valid;
    arty_top_core_sync_engine_selection dut (
        .clk_sync(clk), .rst_sync(rst), .rst(rst),
        .stats_valid(stats_valid), .stats_data(stats), .stats_ready(stats_ready),
        .now(now), .n_en(n_en), .peer_ids(128'hcb007107_c6336404_b70a6091_c0000263),
        .selected_data(selected), .selected_valid(selected_valid), .selected_ready(selected_ready)
    );

    reg [4095:0] line, name;
    integer fd, events = 0, scenarios = 0, cycles, fields;
    initial begin
        fd = $fopen("tools/golden/ntpclient/vectors/selection.txt", "r");
        if (!fd) $fatal(1, "selection vectors unavailable");
        @(negedge clk);
        while ($fgets(line, fd)) begin
            if ($sscanf(line, "scenario %s %d", name, n_en) == 2) begin
                rst = 1;
                repeat (2) @(negedge clk);
                rst = 0;
                scenarios = scenarios + 1;
            end else if ($sscanf(line, "stat %h %h %h %h %h %h %h %h %h %h %h %h %h %h",
                         now, peer, valid, offset, delay_q32, disp, jitter, reach, stratum,
                         leap, ref_id, root_delay, root_disp, t4) == 14) begin
                stats = {16'h4005, peer, valid, offset, delay_q32, disp, jitter, reach,
                         stratum, leap, ref_id, root_delay, root_disp, t4};
                if (!$fgets(line, fd)) $fatal(1, "missing result after stat");
                fields = $sscanf(line, "sel %h %h %h %h %h %h %h %h %h %h %h %h %h",
                                 valid, peer, offset, jitter, distance, stratum, leap,
                                 ref_id, root_delay, root_disp, delay_q32, disp, t4);
                if (fields != 13) $fatal(1, "invalid result in %0s", name);
                expected = {16'h4005, valid, peer, offset, jitter, distance, stratum, leap,
                            ref_id, root_delay, root_disp, delay_q32, disp, t4};
                stats_valid = 1;
                @(posedge clk);
                if (stats_ready !== 1) $fatal(1, "input refused in %0s", name);
                @(negedge clk);
                stats_valid = 0;
                stats = 'x;
                // Force the result to wait past the 545-cycle upper bound.
                if (events % 7 == 0) repeat (560) @(negedge clk);
                selected_ready = 1;
                cycles = 0;
                do begin
                    @(posedge clk);
                    cycles = cycles + 1;
                    if (cycles > 545) $fatal(1, "timeout in %0s", name);
                end while (selected_valid !== 1);
                if (selected !== expected)
                    $fatal(1, "%0s event %0d got %h expected %h", name, events, selected, expected);
                @(negedge clk);
                selected_ready = 0;
                events = events + 1;
            end else if ($sscanf(line, "%s", name) == 1 && name != "#")
                $fatal(1, "unexpected vector line %0s", line);
        end
        $fclose(fd);
        if (events < 1000 || scenarios < 300) $fatal(1, "incomplete vector set");
        $display("PASS selection: %0d scenarios, %0d events", scenarios, events);
        $finish;
    end
endmodule
