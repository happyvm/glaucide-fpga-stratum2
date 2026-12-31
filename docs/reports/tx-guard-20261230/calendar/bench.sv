// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// No LI vote. UTC days and guard eligibility come from Python datetime.
// Only the two generated discipline blocks are instantiated.
module calendar_guard;
    reg clk=0, reset=1, valid=0, servo=1;
    reg [63:0] now;
    reg [508:0] sample;
    wire [95:0] snapshot={now,16'd0,16'd1};
    wire ready, synced, pulse, notice;
    wire [1:0] published, immediate;
    wire [31:0] midnight;
    wire [7:0] stratum, status;
    arty_top_core_sync_engine_state state(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(snapshot),
        .sel_data(sample), .sel_valid(valid), .sel_ready(ready),
        .servo_synced(servo), .corrected_at(now), .precision(8'he8),
        .peer_ref0(32'd1), .peer_ref1(32'd2), .peer_ref2(32'd3), .peer_ref3(32'd4),
        .synced(synced), .stratum(stratum), .leap(published),
        .leap_boundary(midnight), .clock_leap(immediate));
    arty_top_core_sync_engine_leap_apply control(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(snapshot),
        .stratum(stratum), .li(published), .clock_li(immediate), .boundary(midnight),
        .servo_step(96'd0), .servo_pulse(1'b0), .pulse(pulse), .status(status),
        .leaps_ready(1'b1), .leaps_valid(notice));

    integer day, fd, fields, trials, rises, falls;
    reg [31:0] anchor, expected_before, expected_after;
    reg eligible, expected_guard, last_guard;
    reg before_rtl;
    localparam [31:0] THRESHOLD = 32'hfc00_0000;

    task automatic tick;
        begin
            #19;
            if (valid && ready!==1) $fatal(1,"selection refused");
            #1 clk=1;
            #20 clk=0;
        end
    endtask
    task automatic observe(input reg guard);
        reg [7:0] wanted;
        reg [1:0] wanted_li;
        begin
            wanted=(servo ? 8'd2 : 8'd16) | (guard ? 8'd32 : 8'd0);
            wanted_li=servo ? 0 : 3;
            if (synced!==servo || published!==wanted_li || immediate!==wanted_li ||
                notice!==0 || pulse!==0 || stratum!==wanted || status!==wanted)
                $fatal(1,"day=%0d anchor=%08h now=%016h servo=%0d sync=%0d LI=%0d/%0d step=%0d notice=%0d stratum=%02h status=%02h want=%02h",
                    day,anchor,now,servo,synced,published,immediate,pulse,notice,stratum,status,wanted);
            if (stratum[5] && !last_guard) rises=rises+1;
            if (!stratum[5] && last_guard) falls=falls+1;
            last_guard=stratum[5];
        end
    endtask
    task automatic at_fraction(input [31:0] sec, input [31:0] frac,
                               input reg previous, input reg following);
        begin
            now={sec,frac};
            #0; observe(previous);
            tick();
            observe(following);
        end
    endtask
    task automatic window(input [31:0] sec, input reg guard, input [31:0] next_boundary);
        integer i;
        reg [31:0] frac;
        begin
            // The input snapshots jump over intervals of constant eligibility.
            // Test the individual Q32 codes adjacent to the inclusive threshold.
            at_fraction(sec,THRESHOLD-1,0,0);
            if (midnight!==expected_before) $fatal(1,"wrong day boundary %0d %08h",day,midnight);
            at_fraction(sec,THRESHOLD,0,guard);
            at_fraction(sec,THRESHOLD+1,guard,guard);
            // More than a full counter period in the eligible interval.
            for (i=0;i<33;i=i+1)
                at_fraction(sec,32'hfe00_0000+i*172,guard,guard);
            at_fraction(sec,32'hffff_ffff,guard,guard);
            for (i=0;i<33;i=i+1) begin
                frac=(i*64'd4294967296)/25000000;
                at_fraction(sec+1,frac,guard && i<31,guard && i<30);
            end
            if (midnight!==next_boundary)
                $fatal(1,"bad next boundary %0d %08h expected %08h",day,midnight,next_boundary);
        end
    endtask
    task automatic trial;
        integer i;
        begin
            expected_guard=eligible && !before_rtl;
            last_guard=0;
            now={anchor-32'd3,32'd0};
            sample=0;
            sample[508:493]=1;
            sample[492]=1;
            sample[297:290]=1;
            sample[63:0]=now;
            reset=1; valid=0; repeat(2) tick();
            reset=0; valid=1; tick(); valid=0;
            repeat(24) tick();
            observe(0);
            // The preceding second always stays open, even on a month end.
            at_fraction(anchor-3,THRESHOLD,0,0);
            at_fraction(anchor-3,32'hffff_ffff,0,0);
            for (i=0;i<24;i=i+1) at_fraction(anchor-2,i*172,0,0);
            window(anchor-2,expected_guard,expected_before);
            window(anchor-1,expected_guard,expected_after);
            at_fraction(anchor,THRESHOLD,0,0);
            at_fraction(anchor,32'hffff_ffff,0,0);
            trials=trials+1;
        end
    endtask
    initial begin
        trials=0; rises=0; falls=0;
        before_rtl=$test$plusargs("before");
        fd=$fopen("vectors.txt","r");
        if (!fd) $fatal(1,"no vectors");
        while (!$feof(fd)) begin
            fields=$fscanf(fd,"%d %h %h %h %d %d\n",day,anchor,expected_before,expected_after,eligible,servo);
            if (fields!=6) $fatal(1,"bad vector");
            trial();
        end
        $fclose(fd);
        $display("RESULT %0d %0d %0d",trials,rises,falls);
        $finish;
    end
endmodule
