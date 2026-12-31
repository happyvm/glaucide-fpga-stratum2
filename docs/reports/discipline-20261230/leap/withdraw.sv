// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// The two emitted units see one time snapshot on every slow clock edge.
module withdrawal;
    localparam [31:0] BOUNDARY = 32'd3644697600;
    reg clk=0, reset=1, valid=0;
    reg [63:0] now;
    reg [508:0] sample;
    wire [95:0] snapshot={now,16'd0,16'd1};
    wire ready, synced, pulse, notice;
    wire [1:0] published, immediate;
    wire [31:0] midnight;
    wire [7:0] stratum;
    wire [95:0] step;
    wire [15:0] generation;
    arty_top_core_sync_engine_state state(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(snapshot),
        .sel_data(sample), .sel_valid(valid), .sel_ready(ready),
        .servo_synced(1'b1), .corrected_at(now), .precision(8'he8),
        .peer_ref0(32'd1), .peer_ref1(32'd2), .peer_ref2(32'd3), .peer_ref3(32'd4),
        .synced(synced), .stratum(stratum), .leap(published),
        .leap_boundary(midnight), .clock_leap(immediate));
    arty_top_core_sync_engine_leap_apply control(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(snapshot),
        .stratum(stratum), .li(published), .clock_li(immediate), .boundary(midnight),
        .servo_step(96'd0), .servo_pulse(1'b0), .step(step), .pulse(pulse),
        .leaps_ready(1'b1), .leaps_valid(notice), .leaps_data(generation));
    integer fired;
    task tick;
        begin
            #19;
            if (!reset) begin
                if (valid && ready!==1) $fatal(1,"lost vote");
                if (pulse!==notice || (pulse && generation!==1)) $fatal(1,"notice");
                if (pulse) fired=fired+1;
            end
            #1 clk=1;
            #20 clk=0;
        end
    endtask
    task trial(input integer li, input integer advance);
        integer i, expected;
        reg [63:0] target;
        begin
            target={BOUNDARY-(li==2),32'd0};
            now=target-64'd172*100;
            sample=0;
            sample[508:493]=1;
            sample[492]=1;
            sample[297:290]=1;
            sample[289:288]=li;
            sample[63:0]=now;
            fired=0; reset=1; valid=0; repeat(3) tick();
            reset=0;
            for (i=-100; i<0; i=i+1) begin
                if (i==-5 && (control.armed!==li || midnight!==BOUNDARY || synced!==1))
                    $fatal(1,"vote not armed");
                valid=(i==-99 || i==-advance);
                if (i==-advance) sample[289:288]=0;
                sample[63:0]=now;
                tick();
                now=now+172;
            end
            // -1 is the no-withdrawal control. 0 changes the vote exactly
            // on the target edge, after the combinational step decision.
            valid=(advance==0);
            if (valid) sample[289:288]=0;
            sample[63:0]=now;
            #0;
`ifdef TX_GUARD
            expected=(advance<=0);
`else
            expected=(advance<=0 || (li==1 && advance==1));
`endif
            if (now!==target || fired || pulse!==expected[0] || synced!==1)
                $fatal(1,"boundary %d %d %b",li,advance,pulse);
            if (pulse && step!==(li==1 ? -(96'd1<<64) : (96'd1<<64)))
                $fatal(1,"wrong sign");
            $display("%0d,%0d,%0d,%0d,%0d,%0d",li,advance,state.leap_vote,immediate,published,pulse);
            tick();
            valid=0;
            repeat(6) begin now=now+172; tick(); end
            if (fired!=expected) $fatal(1,"repeat");
        end
    endtask
    integer sign, before_edge;
    initial begin
        $display("li,lead_cycles,stored_vote,clock_li,public_li,step");
        for (sign=1; sign<=2; sign=sign+1)
            for (before_edge=-1; before_edge<=4; before_edge=before_edge+1)
                trial(sign,before_edge);
        $finish;
    end
endmodule
