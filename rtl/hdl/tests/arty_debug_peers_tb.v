// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module arty_debug_peers_tb;
    reg clk=0, rst=1, epoch=0;
    reg sample_fire=0, stat_fire=0, select_fire=0;
    reg [364:0] sample_data=0;
    reg [437:0] stat_data=0;
    reg [493:0] select_data=0;
    wire [287:0] snapshot;
    always #1 clk=~clk;
    arty_debug_peers #(.CLOCK_HZ(4)) dut (
        .clk(clk), .rst(rst), .epoch(epoch),
        .sample_fire(sample_fire), .sample_data(sample_data),
        .stat_fire(stat_fire), .stat_data(stat_data),
        .select_fire(select_fire), .select_data(select_data),
        .snapshot(snapshot)
    );
    initial begin
        repeat (2) @(negedge clk);
        rst=0;
        if (snapshot[255:224] !== 32'hffffffff) $fatal(1,"initial age");
        sample_data[363:362]=2;
        sample_fire=1;
        stat_data[436:435]=2;
        stat_data[434]=1;
        stat_data[177:170]=8'h35;
        stat_data[169:162]=1;
        stat_data[161:160]=2;
        stat_fire=1;
        select_data[492:490]=3'b110;
        select_fire=1;
        @(negedge clk);
        sample_fire=0; stat_fire=0; select_fire=0;
        if (snapshot[159:128] !== 32'h0004d406 || snapshot[127:96] !== 0 ||
            snapshot[31:0] !== 6) $fatal(1,"peer and selection snapshot: %h",snapshot);
        repeat (4) @(negedge clk);
        if (snapshot[127:96] !== 1) $fatal(1,"age did not advance");
        if (snapshot[255:224] !== 32'hffffffff) $fatal(1,"unknown age changed");
        stat_data[434]=0;
        stat_data[177:170]=0;
        stat_fire=1;
        @(negedge clk);
        stat_fire=0;
        if (snapshot[146] !== 0 || snapshot[145:138] !== 0) $fatal(1,"reach not cleared");
        epoch=1;
        @(negedge clk);
        if (snapshot[127:96] !== 32'hffffffff || snapshot[31:0] !== 8)
            $fatal(1,"epoch did not invalidate telemetry");
        $display("PASS");
        $finish;
    end
endmodule
