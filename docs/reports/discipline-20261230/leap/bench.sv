// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
`default_nettype none
module bench;
    reg clk_sync = 0, clk_net = 0, clk = 0;
    reg rst = 1;
    wire rst_sync=rst, rst_net=rst;
    integer phase, warning, ticks, startup;
    initial begin
        if (!$value$plusargs("phase=%d",phase) ||
            !$value$plusargs("li=%d",warning) ||
            !$value$plusargs("ticks=%d",ticks)) $fatal(1,"Need +phase, +li, +ticks");
        if (!$value$plusargs("startup=%d",startup)) startup=0;
        #(phase+5);
        forever #5 clk=~clk;
    end
    initial begin #20; forever #20 clk_sync=~clk_sync; end
    initial begin #10; forever #10 clk_net=~clk_net; end

    // DUT
    // Bit 5 of the split status now requests a TX drain. Check the
    // protocol fields independently of the guard on this loop bench.
`ifdef TX_GUARD
    wire [7:0] protocol_status = stratum & 8'hdf;
`else
    wire [7:0] protocol_status = stratum;
`endif
    localparam [31:0] BOUNDARY=32'd3644697600;
    localparam [95:0] INCR=96'h2af31dc461;
    localparam [63:0] OFFSET=64'd2000000;
    wire [31:0] target=BOUNDARY-(warning==2);
    wire [95:0] ahead=startup==1 ? (96'd1<<64) :
                      startup==-1 ? -(96'd1<<64) : {target,64'h0}-INCR*ticks;
    wire [95:0] jump=warning==1 ? -(96'd1<<64) : (96'd1<<64);
    reg [379:0] sample_word;
    reg sample_valid = 0;
    assign smp_tx_data=sample_word;
    assign smp_tx_valid=sample_valid;
    assign miss_tx_valid=0;
    assign miss_tx_data='0;

    // Actual 50 MHz sample channel, T4 from the returned network time.
    // The test drives no internal register, selection, command or time.
    task automatic send_sample(input [1:0] peer, input [63:0] offset, input [1:0] li);
        begin
            @(negedge clk_net);
            while (!smp_tx_ready) @(negedge clk_net);
            sample_word={time_rw[15:0],peer,offset,64'd42949673,64'd256,
                         time_rw[95:32],8'd1,li,32'h47505300,32'd0,32'd0};
            sample_valid=1;
            @(negedge clk_net);
            sample_valid=0;
        end
    endtask
`ifdef NOTICE
    reg sent_notice=0;
    always @(posedge clk_sync) if (!rst) begin
        if (sync.engine.servo.leaps_valid !== sent_notice)
            $fatal(1,"Lost or repeated leap notification");
        if (sent_notice && (sync.engine.servo.leaps_data !== 16'd1 ||
                            sync.engine.servo.leaps_ready !== 1'b1 ||
                            sync.engine.ssync !== 0 || sync.trm !== 0))
            $fatal(1,"Notification did not immediately inhibit the stale PI result");
        if (sync.engine.leap_apply.leaps_valid !== sync.engine.leap_apply.due)
            $fatal(1,"Wrong notification source");
        sent_notice=sync.engine.leap_apply.due;
    end
`endif
    integer cycles=0, issued=0, fired=0, applied=0, updates=0;
    integer proc_at=0, leap_at=0, returned=0, network=0;
    integer phase_at=0, active=0, late=0, fast_active=0, advertised=0;
    integer premature=0, published=0;
    integer leap_ns=0, step_ns=0, masked_ns=0, lock_ns=0;
    always @(posedge clk_sync) if(!rst) begin
        cycles=cycles+1;
        if (startup!=0 && updates==1) begin
            if (sync.engine.ssync === 1) premature=premature+1;
            else if (sync.engine.ssync !== 0) $fatal(1,"Unknown acquisition status");
        end
        if (sync.engine.servo.ev) begin
            if (sync.engine.sv_rx_data[508:493] !== slow_time[15:0] ||
                updates != slow_time[15:0]) $fatal(1,"Invalid epoch or duplicate");
            case (updates)
                0: if (sync.engine.servo.th !== ahead[95:32]) $fatal(1,"Initial offset");
                1: begin
                    if (sync.engine.servo.th !== OFFSET) $fatal(1,"PI offset");
                    proc_at=cycles;
                end
                2: if (sync.engine.servo.th !== -OFFSET) $fatal(1,"Fresh offset");
                default: $fatal(1,"Unexpected decision");
            endcase
            updates=updates+1;
        end
        if (sync.en) begin
            if (!commands_tx_valid || !commands_tx_ready) $fatal(1,"Lost pulse");
            if (issued==0) begin
                if (!sync.engine.servo_pulse || sync.ste !== {ahead[95:32],32'd0})
                    $fatal(1,"Not an NSET step");
            end else if (issued==1) begin
                if (!warning || sync.engine.servo_pulse || !sync.engine.leap_apply.due ||
                    slow_time[95:64] !== target || sync.ste !== jump || !advertised)
                    $fatal(1,"Unexpected leap");
                leap_at=cycles;
                leap_ns=$time;
                phase_at=sync.engine.servo.ph;
            end else $fatal(1,"Repeated step");
            issued=issued+1;
        end
        if (!returned && slow_time[15:0]==2) returned=cycles;
        if (updates<3 && sync.trm!==0 && sync.trm!==671088)
            $fatal(1,"Unexpected positive trim");
        if (sync.trm==671088) begin
            active=active+1;
            if (leap_at!=0 && cycles>leap_at) late=late+1;
        end
        if (cycles>18000) $fatal(1,"Timeout");
    end

    // Reconstruct every accumulator increment independently. Frequency
    // passes through two preparation registers. A phase step is immediate.
    reg [95:0] expected=0, inc1=INCR, inc2=INCR;
    reg pulse_expected=0;
    always @(posedge clk) if (!rst) begin
        if (fast_time !== expected || stepped !== pulse_expected)
            $fatal(1,"Accumulator mismatch");
        if (step_en) begin
            if ((fired==0 && step !== {ahead[95:32],32'd0}) ||
                (fired==1 && step !== jump) || fired>1) $fatal(1,"Bad received pulse");
            if (fired==1) step_ns=$time;
            fired=fired+1;
        end else if (step !== 0) $fatal(1,"Idle step was not masked");
        if (stepped) applied=applied+1;
        if (trim==671088) fast_active=fast_active+1;
        expected=expected + inc2 + step;
        inc2=inc1;
        inc1=INCR+{{64{trim[31]}},trim};
        pulse_expected=step_en;
    end

    always @(posedge clk_net) if (!rst) begin
        if (startup!=0 && updates==1 && synced!==0) published=published+1;
        if (time_rw[15:0]==1 && synced &&
            protocol_status=={warning[1:0],6'd2}) advertised=1;
        if (time_rw[15:0]==2) begin
            if (!network) begin
                network=1;
                masked_ns=$time;
            end
            if (synced) begin
                if (updates!=3 || protocol_status!==8'd2 || ref_ts[63:32]!==time_rw[95:64])
                    $fatal(1,"Stale synchronization or repeated LI");
                if (!lock_ns) lock_ns=$time;
            end else if (protocol_status!==8'd16) $fatal(1,"Bad alarm stratum");
        end
    end
    integer x;
    initial begin
        repeat (8) @(negedge clk_sync);
        #2 rst=0;
        repeat(30) @(negedge clk_sync);
        for (x=0; x<16; x=x+1)
            send_sample(x[1:0],ahead[95:32],0);
        repeat(1500) @(negedge clk_sync);
        if (time_rw[15:0]!==1) $fatal(1,"NSET not reached");
        for (x=0; x<16; x=x+1)
            send_sample(x[1:0],OFFSET,warning[1:0]);
        repeat(1500) @(negedge clk_sync);
        if (updates!=2 || !advertised) $fatal(1,"Quorum not reached");
        if (warning!=0) begin
            if (time_rw[15:0]!==2 || synced || !returned) $fatal(1,"Leap did not retire");
            // Keep the very same LI to check the consumed-boundary mask.
            for (x=0; x<16; x=x+1)
                send_sample(x[1:0],-OFFSET,warning[1:0]);
            repeat(1500) @(negedge clk_sync);
            if (!lock_ns || updates!=3 || !sync.engine.leap_apply.consumed ||
                sync.engine.leap_apply.armed!==0) $fatal(1,"Failed to recover");
        end else if (time_rw[15:0]!==1 || updates!=2 || !synced)
            $fatal(1,"No-leap control");
        if (issued!=1+(warning!=0) || fired!=issued || applied!=issued ||
            !synced || protocol_status!==2) $fatal(1,"Incorrect final state");
        if (startup!=0) $display("STARTUP %0d %0d",premature,published);
        $display("RESULT %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
                issued,proc_at,leap_at,phase_at,step_ns-leap_ns,masked_ns-leap_ns,
                returned-leap_at,active,late,fast_active,lock_ns-masked_ns,
                $signed(sync.engine.servo.freq),$signed(trim));
        $finish;
    end
endmodule
