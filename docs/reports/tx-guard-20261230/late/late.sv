// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// SyncState -> LeapApply, sampled once per 25 MHz edge. The UTC inputs are
// synthetic, so a command is observed but never fed back into the clock.
module late;
    localparam [31:0] BOUNDARY = 32'd3644697600;
    localparam [95:0] SERVO = 96'h1234_5678_aaaa_bbbb_0000_0000;
    localparam FIRST=0, WITHDRAW=1, RESTORE=2, START_MID=3, SERVO_HIT=4,
        ALARM=5, FLIP=6, REPEAT=7, MID=8, LAST=9, NO_VOTE=10, FRACTION=11;
    reg clk=0, reset=1, valid=0, servo_pulse=0, alarm=0;
    reg [63:0] now;
    reg [508:0] sample;
    wire [95:0] snapshot={now,16'd0,16'd1};
    wire ready, synced, pulse, notice;
    wire [1:0] published, immediate;
    wire [31:0] midnight;
    wire [7:0] stratum, status;
    wire [95:0] step;
    wire [15:0] generation;
    arty_top_core_sync_engine_state state(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(snapshot),
        .sel_data(sample), .sel_valid(valid), .sel_ready(ready),
        .servo_synced(1'b1), .corrected_at(now), .precision(8'he8),
        .peer_ref0(32'd1), .peer_ref1(32'd2), .peer_ref2(32'd3), .peer_ref3(32'd4),
        .synced(synced), .stratum(stratum), .leap(published),
        .leap_boundary(midnight), .clock_leap(immediate));
    // ALARM and SERVO_HIT are command-port priority checks. Neither case
    // asserts that an acquired servo can actually produce NSET here.
    wire [1:0] warning=alarm ? 2'd3 : immediate;
    arty_top_core_sync_engine_leap_apply control(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(snapshot),
        .stratum(stratum), .li(published), .clock_li(warning), .boundary(midnight),
        .servo_step(SERVO), .servo_pulse(servo_pulse), .step(step), .pulse(pulse),
        .status(status), .leaps_ready(1'b1), .leaps_valid(notice), .leaps_data(generation));
    integer fired, cmd_cycle, servo_count, cycle, requested, observed_li, advertised;
    integer target_arm, target_warning;
    reg [31:0] cmd_fraction;
    task tick;
        begin
            #19;
            if (!reset) begin
                if (valid && ready!==1) $fatal(1,"lost vote at %0d",cycle);
                if ((notice!==1 && notice!==0) || pulse!==(servo_pulse | notice) || (servo_pulse && notice))
                    $fatal(1,"arbitration");
                if (servo_pulse) begin
                    servo_count=servo_count+1;
                    if (step!==SERVO) $fatal(1,"servo data");
                end
                if (notice) begin
                    if (generation!==1) $fatal(1,"epoch");
                    if (step!==(requested==1 ? -(96'd1<<64) : (96'd1<<64))) $fatal(1,"sign");
                    fired=fired+1;
                    cmd_cycle=cycle;
                    cmd_fraction=now[31:0];
                end
                if (cycle==0) begin
                    target_arm=control.armed;
                    target_warning=warning;
                end
                if (cycle>=0 && status[7:6]==requested) advertised=advertised+1;
                if (cycle>=0 && observed_li==-1 && warning==requested) observed_li=cycle;
            end
            #1 clk=1;
            #20 clk=0;
        end
    endtask
    task report(input [8*18-1:0] labeltext, input integer li, input integer lead);
        begin
            $display("%0s,%0d,%0d,%0d,%0d,%0d,%0d,%0d,%08h,%0d,%0d",
                labeltext,li,lead,target_arm,target_warning,observed_li,fired,
                cmd_cycle,cmd_fraction,servo_count,advertised);
        end
    endtask
    // Keep the same controller after a timely leap or a missed deletion.
    // Present a fresh selection before the next month boundary.
    task next_month(input [8*18-1:0] labeltext);
        reg [31:0] boundary2;
        begin
            boundary2=BOUNDARY+32'd2678400;
            requested=2;
            now={boundary2-32'd1,32'd0}-64'd172*100;
            fired=0; cmd_cycle=-1; cmd_fraction=0; servo_count=0; observed_li=-1; advertised=0;
            for (cycle=-100; cycle<=15; cycle=cycle+1) begin
                valid=(cycle==-99 || cycle==-70);
                sample[289:288]=2;
                sample[63:0]=now;
                if (cycle==-5 && (midnight!==boundary2 || synced!==1 || control.armed!==2))
                    $fatal(1,"next calendar/sync not ready");
                tick();
                now=now+172;
            end
            report(labeltext,2,70);
            if (fired!==1 || cmd_cycle!==0 || advertised!=0) $fatal(1,"next month");
        end
    endtask
    task trial(input [8*18-1:0] labeltext, input integer kind, input integer li,
               input integer lead, input integer before_cycle, input integer after_cycle);
        integer expected, first_cycle, last_cycle;
        reg [63:0] target;
        begin
            target={BOUNDARY-(li==2),32'd0};
            requested=li;
            now=target-64'd172*100;
            if (kind==START_MID) now=target+64'h80000000;
            if (kind==FRACTION) now=now+121;
            first_cycle=(kind==START_MID) ? 0 : -100;
            last_cycle=(kind==START_MID) ? 40 : 15;
            sample=0;
            sample[508:493]=1;
            sample[492]=1;
            sample[297:290]=1;
            fired=0; cmd_cycle=-1; cmd_fraction=0; servo_count=0; observed_li=-1; advertised=0;
            reset=1; valid=0; alarm=0; servo_pulse=0; repeat(3) tick();
            reset=0;
            for (cycle=first_cycle; cycle<=last_cycle; cycle=cycle+1) begin
                valid=0;
                if (cycle==first_cycle+1) begin
                    valid=1;
                    sample[289:288]=(kind==FIRST || kind==MID || kind==LAST || kind==NO_VOTE) ? 0 : li;
                end
                if ((kind==FIRST || kind==WITHDRAW) && cycle==-lead) begin
                    valid=1; sample[289:288]=(kind==FIRST) ? li : 0;
                end
                if (kind==RESTORE && (cycle==-1 || cycle==0)) begin
                    valid=1; sample[289:288]=(cycle==-1) ? 0 : li;
                end
                if (kind==FLIP && (cycle==-1 || cycle==0)) begin
                    valid=1; sample[289:288]=(cycle==-1) ? 1 : li;
                end
                if ((kind==MID || kind==LAST) && cycle==1) begin
                    // Skip over repeated snapshots during this same second.
                    now=target+(kind==MID ? 64'h80000000 : 64'hfffff000);
                    valid=1; sample[289:288]=li;
                end
                if (kind==REPEAT && cycle==6) now=target-64'd172*4;
                servo_pulse=(kind==SERVO_HIT && cycle==0);
                alarm=(kind==ALARM && cycle==0);
                if (cycle==-5 && (midnight!==BOUNDARY || synced!==1))
                    $fatal(1,"calendar/sync not ready");
                sample[63:0]=now;
                tick();
                now=now+172;
            end
            report(labeltext,li,lead);
            if (kind==FRACTION && cmd_fraction!==121) $fatal(1,"fraction");
            if (!$test$plusargs("before") && advertised!=0)
                $fatal(1,"LI%0d announced after target",li);
            expected=$test$plusargs("before") ? before_cycle : after_cycle;
            if (fired!==(expected!=-1) || cmd_cycle!==expected || servo_count!==(kind==SERVO_HIT))
                $fatal(1,"%0s lead %0d expected %0d got %0d",labeltext,lead,expected,cmd_cycle);
        end
    endtask
    integer sign, advance;
    initial begin
        $display("case,li,lead,armed_at_target,clock_li_at_target,first_visible_from_target,commands,command_cycle,command_fraction_hex,servo_commands,announced_cycles_after_target");
        for (sign=1; sign<=2; sign=sign+1) begin
            for (advance=4; advance>=-4; advance=advance-1)
                trial("first",FIRST,sign,advance,advance>=2 ? 0 : (sign==2 ? 2-advance : -1),advance>=2 ? 0 : -1);
            for (advance=3; advance>=-1; advance=advance-1)
                trial("withdraw",WITHDRAW,sign,advance,
                    (advance<=0 || (sign==1 && advance==1)) ? 0 : -1,advance<=0 ? 0 : -1);
            trial("repeat",REPEAT,sign,0,0,0);
            trial("none",NO_VOTE,sign,0,-1,-1);
            trial("fraction",FRACTION,sign,0,0,0);
            if (sign==1) next_month("next_after_li1");
            else next_month("next_after_li2");
        end
        trial("restore",RESTORE,1,1,0,-1);
        trial("servo",SERVO_HIT,1,0,1,-1);
        trial("alarm",ALARM,1,0,-1,-1);
        trial("restore",RESTORE,2,1,1,-1);
        trial("flip",FLIP,2,1,2,-1);
        trial("servo",SERVO_HIT,2,0,1,-1);
        trial("alarm",ALARM,2,0,2,-1);
        trial("mid",MID,2,0,3,-1);
        trial("last",LAST,2,0,3,-1);
        trial("start_mid",START_MID,2,0,19,-1);
        next_month("next_after_late");
        $finish;
    end
endmodule
