// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Independent of the month-end guard sweep. No selection, step or vote.
module calendar_limit;
    reg clk=0, reset=1;
    reg [31:0] seconds=0;
    wire [31:0] midnight;
    wire [7:0] stratum;
    always #20 clk=~clk;
    arty_top_core_sync_engine_state state(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw({seconds,64'd0}),
        .sel_data(509'd0), .sel_valid(1'b0), .servo_synced(1'b0),
        .corrected_at(64'd0), .precision(8'he8), .peer_ref0(32'd1),
        .peer_ref1(32'd2), .peer_ref2(32'd3), .peer_ref3(32'd4),
        .stratum(stratum), .leap_boundary(midnight));
    task check_day(input [31:0] sec, input [31:0] expected, input [31:0] reference);
        begin
            seconds=sec;
            repeat(24) @(negedge clk);
            $display("%08h,%08h,%08h,%0d",seconds,expected,midnight,stratum[5]);
            if (midnight!==($test$plusargs("fixed") ? expected : reference) || stratum[5]!==0)
                $fatal(1,"unexpected signature");
        end
    endtask
    initial begin
        repeat(2) @(negedge clk);
        reset=0;
        $display("seconds,expected_boundary,observed_boundary,guard");
        check_day(32'hbc16707f,32'hbc176700,32'hbc176700); // 2136-02-06 06:28:15 UTC
        check_day(32'hbc167080,32'hbc176700,32'hbc17c200); // 2136-02-06 06:28:16 UTC
        check_day(32'hbc1766fd,32'hbc176700,32'hbc17c200); // 2136-02-06 23:59:57 UTC
        check_day(32'hbc17c1ff,32'hbc18b880,32'hbc17c200); // 2136-02-07 06:28:15 UTC
        $finish;
    end
endmodule
