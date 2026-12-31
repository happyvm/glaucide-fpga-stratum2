// SPDX-License-Identifier: Apache-2.0
// Receiver-side experiment. Present the two source transitions to the
// unmodified synchronizers either together or one SYS edge apart.
// One eligible head, no retirement, no prior quarantine or clock step.
`timescale 1ns/1ps
module capture;
    reg clk = 0, rst = 1, classic;
    reg [63:0] stamp, lower;
    reg [1:0] phase;
    reg mark;
    arty_top_core_tx_path_store dut (
        .clk(clk), .rst(rst), .clk_tx(1'b0), .rst_tx(1'b0),
        .frames_data(38'b0), .frames_valid(1'b0), .time_rw({stamp,32'b0}),
        .sfd(1'b0), .underrun(1'b0), .tx_frames_ready(1'b0), .stamps_ready(1'b1)
    );
    function [63:0] ntp(input integer cycle);
        ntp = (cycle * 64'd4294967296) / 100000000;
    endfunction
    task step;
        begin
            #3; clk = 1; #5; clk = 0; #1;
        end
    endtask
    integer scenario, dp, ds, i, slip, nominal, count, idx, events;
    integer err, extra, expected, effect;
    reg [64:0] head;
    task run;
        begin
            rst = 1;
            phase = 0;
            mark = 0;
            stamp = 0;
            #1; step();
            rst = 0;
            nominal = 64 + slip;
            lower = ntp(nominal+2) - {{32{err[31]}},err[31:0]} - 64'd429;
            head = {classic,lower};
            extra = ntp(nominal+2+ds) - ntp(nominal+2);
            // After a detected phase change the cadence integrator subtracts
            // three. Before it, each additional SYS sample adds one.
            effect = slip + ds - ((ds > dp) ? 4 : 0);
            expected = classic ? (err + extra < -429 || err + extra > 429) : effect >= 9;
            idx = 0;
            count = 0;
            events = 0;
            for (i=0; i<=nominal+6; i=i+1) begin
                // Initial phase edge, then 16 intervals of 4 or 5 SYS cycles.
                // Only the last edge may be observed one sample later.
                if (i == idx && count <= 16) begin
                    phase = {~phase[0],phase[1]};
                    count = count + 1;
                    idx = idx + 4 + (count <= slip);
                    if (count == 16) idx = idx + dp;
                end
                mark = i >= nominal + ds;
                stamp = ntp(i);
                #1;
                if (dut.quarantine !== 0 || dut.pending !== 0) $fatal(1,"unexpected quarantine");
                if (dut.sfd_e) begin
                    events = events + 1;
                    if (i != nominal+2+ds || $signed(dut.drift) !== effect)
                        $fatal(1,"sample cycle=%d drift=%d expected=%d",i,$signed(dut.drift),effect);
                    if (dut.reject_w !== expected[0]) $fatal(1,"decision exp%0d got%0d err%0d elapsed%h",expected,dut.reject_w,err,dut.elapsed);
                end
                step();
            end
            if (events != 1 || dut.expire !== expected[0] || dut.launched !== 1)
                $fatal(1,"registered decision");
            $display("%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",classic,slip,err,dp,ds,effect,extra,dut.expire);
        end
    endtask
    initial begin
        force dut.phase = phase;
        force dut.t_sfd = mark;
        force dut.target_head = head;
        force dut.reply = 1'b1;
        // First phase change observed at SYS index 2.
        force dut.lag_head = 18'd2;
        $display("classic,slip_sys,error_ntp,phase_delay,sfd_delay,drift_sys,extra_ntp,expire");
        for (dp=0;dp<=1;dp=dp+1)
            for (ds=0;ds<=1;ds=ds+1) begin
                classic = 0;
                err = 0;
                for (slip=0;slip<=12;slip=slip+1) run();
                classic = 1;
                slip = 0;
                for (scenario=0;scenario<10;scenario=scenario+1) begin
                    case (scenario)
                        0: err = -473;
                        1: err = -472;
                        2: err = -430;
                        3: err = -429;
                        4: err = 0;
                        5: err = 386;
                        6: err = 387;
                        7: err = 428;
                        8: err = 429;
                        9: err = 430;
                    endcase
                    run();
                end
            end
        $finish(0);
    end
endmodule
