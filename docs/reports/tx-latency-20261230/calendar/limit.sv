// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Extend the four-point limit test to the last 86400 unfolded seconds.
// The UTC boundaries below are wire seconds counted from 1900 modulo 2^32.
module calendar_limit;
    localparam [31:0] FIRST   = 32'hbc16_7080; // 2136-02-06 06:28:16
    localparam [31:0] FEB_07  = 32'hbc17_6700; // 2136-02-07 00:00:00
    localparam [31:0] FEB_08  = 32'hbc18_b880; // 2136-02-08 00:00:00
    localparam [31:0] JAN_01  = 32'hbc17_c200; // 2000-01-01 00:00:00
    localparam [31:0] JAN_02  = 32'hbc19_1380; // 2000-01-02 00:00:00
    reg clk=0, reset=1, old_rtl;
    reg [31:0] seconds=0;
    wire [31:0] midnight;
    wire [7:0] stratum;
    integer i, mismatches=0;
    always #20 clk=~clk;
    arty_top_core_sync_engine_state state(
        .clk_sync(clk), .rst_sync(reset), .rst(reset),
        .time_rw({seconds,32'hfc00_0000,32'd0}),
        .sel_data(509'd0), .sel_valid(1'b0), .servo_synced(1'b0),
        .corrected_at(64'd0), .precision(8'he8), .peer_ref0(32'd1),
        .peer_ref1(32'd2), .peer_ref2(32'd3), .peer_ref3(32'd4),
        .stratum(stratum), .leap_boundary(midnight));

    task automatic check_day(input [31:0] sec, input [31:0] expected,
                             input [31:0] reference);
        begin
            seconds=sec;
            repeat(24) @(negedge clk);
            if (midnight!==expected) mismatches=mismatches+1;
            if (midnight!==(old_rtl ? reference : expected) || stratum!==8'd16)
                $fatal(1,"seconds=%08h expected=%08h reference=%08h seen=%08h stratum=%02h",
                       seconds,expected,reference,midnight,stratum);
        end
    endtask

    initial begin
        old_rtl=$test$plusargs("before");
        repeat(2) @(negedge clk);
        reset=0;
        check_day(FIRST-1,FEB_07,FEB_07);
        for (i=0;i<86400;i=i+1)
            check_day(FIRST+i,(FIRST+i<FEB_07) ? FEB_07 : FEB_08,JAN_01);
        // The next code denotes the start of the chosen unfolding interval.
        check_day(JAN_01,JAN_02,JAN_02);
        if (mismatches!==(old_rtl ? 86400 : 0)) $fatal(1,"mismatch count");
        $display("last_seconds,controls,wrong_boundaries");
        $display("%0d,2,%0d",i,mismatches);
        $finish;
    end
endmodule
