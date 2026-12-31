// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Standalone port stimulus on the emitted, tagged, split-profile servo.
// All event times are 32.32 values. One cycle in the discipline domain is 40 ns.
module bench;
    localparam [63:0] Q = 64'd1 << 32;
    localparam [63:0] SMALL = 64'd1 << 19;
    localparam [63:0] NEG = -(64'd1 << 21);
    localparam [63:0] PANIC = 1001 * Q;
    reg clk_sync = 0, rst_sync, sel_valid;
    reg [7:0] poll_log2;
    reg [508:0] sel_data;
    reg [63:0] now_q;
    reg [15:0] gen;
    reg leaps_valid, delayed_notice;
    wire [15:0] issuing_epoch = delayed_notice ? gen - 16'd1 : gen;
    wire sel_ready, step_en, synced, leaps_ready;
    wire [31:0] trim;
    wire [95:0] step;
    wire [2:0] state;
    wire [63:0] corrected_at;
    arty_top_core_sync_engine_servo dut(
        .rst_sync(rst_sync), .rst(rst_sync), .clk_sync(clk_sync),
        .time_rw({now_q,16'h0,gen}), .poll_log2(poll_log2),
        .sel_data(sel_data), .sel_valid(sel_valid), .sel_ready(sel_ready),
`ifdef LEAPS
        .leaps_data(issuing_epoch), .leaps_valid(leaps_valid), .leaps_ready(leaps_ready),
`endif
        .trim(trim), .step(step), .step_en(step_en),
        .state(state), .synced(synced), .corrected_at(corrected_at)
    );
    integer pulses;
    reg must_hold;
    reg [31:0] held_trim;
    task tick;
        begin
            #19;
            if (sel_valid && sel_ready !== 1) $fatal(1, "input refused");
            if (leaps_valid && leaps_ready !== 1) $fatal(1, "leap refused");
            if (must_hold && trim !== held_trim)
                $fatal(1, "unexpected pre-edge trim %0d, expected %0d, phase %0d",
                       $signed(trim), $signed(held_trim), dut.ph);
            #1 clk_sync = 1;
            #1;
            if (step_en) pulses = pulses + 1;
`ifdef LEAPS
            if (dut.step_wait && synced !== 0) $fatal(1, "premature sync during step");
`endif
            if ((^{dut.ph, dut.freq, dut.tr, trim, step_en, state, synced,
                   corrected_at}) === 1'bx) $fatal(1, "unknown output");
            #19 clk_sync = 0;
        end
    endtask
    task init_case(input integer p, input [15:0] epoch);
        begin
            poll_log2 = p;
            leaps_valid = 0;
            delayed_notice = 0;
            must_hold = 0;
            sel_valid = 0;
            sel_data = 0;
            now_q = 65536 * Q;
            gen = epoch;
            pulses = 0;
            rst_sync = 1;
            repeat (2) tick();
            rst_sync = 0;
            repeat (2) tick();
        end
    endtask
    task send(input [15:0] epoch, input [63:0] t4, input [63:0] off);
        begin
            sel_data = 0;
            sel_data[508:493] = epoch;
            sel_data[492] = 1;
            sel_data[489:426] = off;
            sel_data[297:290] = 1;
            sel_data[63:0] = t4;
            sel_valid = 1;
            tick();
            sel_valid = 0;
            sel_data = 0;
        end
    endtask
    task wait_idle;
        integer n;
        begin
            for (n=0; dut.ph != 0 && n<61; n=n+1) tick();
            if (dut.ph !== 0) $fatal(1, "did not return to idle");
            repeat (2) tick();
        end
    endtask
    task duplicate(input [15:0] epoch, input [63:0] t4);
        reg [63:0] time_ref;
        reg [31:0] f_ref, tr_ref;
        reg [2:0] state_ref;
        begin
            time_ref = corrected_at;
            state_ref = state;
            f_ref = dut.freq;
            tr_ref = dut.tr;
            send(epoch, t4, PANIC);
            if (dut.ph != 0 || state != state_ref || corrected_at != time_ref ||
                dut.freq != f_ref || dut.tr != tr_ref || step_en)
                $fatal(1, "delayed or duplicate selection changed discipline");
        end
    endtask
    // The acquisition step has no multi-cycle pipeline. A selection received
    // before feedback must not cause another step or even a panic.
    task acquisition(input integer polarity, input integer count);
        reg [63:0] delta, t4;
        begin
            init_case(6, 16'h100);
            delta = polarity < 0 ? -Q : Q;
            t4 = now_q - Q;
            duplicate(16'hff, t4);
            send(gen, t4, delta);
            if (!step_en || step != {delta,32'b0} || corrected_at != now_q+delta ||
                state != 3 || dut.ph != 0 || trim != 0)
                $fatal(1, "bad acquisition step");
            duplicate(gen, t4 + 1);
            duplicate(gen + count, t4 + 1);
            now_q = now_q + delta + Q;
            gen = gen + count;
            duplicate(16'h100, t4 + 1);
            send(gen, t4, SMALL);
            if (dut.ph != 6) $fatal(1, "first corrected sample refused");
            wait_idle();
            duplicate(gen, t4);
            if (!synced || trim == 0 || dut.freq != 0 || corrected_at != now_q || pulses != 1)
                $fatal(1, "first corrected sample corrupted");
            $display("STEP %0d %0d", polarity, count);
        end
    endtask
`ifdef LEAPS
    // A real selection may appear at the same front as the new clock
    // snapshot. An announcement about the old generation has then expired.
    task simultaneous(input integer polarity, input integer notice);
        integer i;
        begin
            init_case(6, 16'h100);
            for (i=0; i<4; i=i+1) begin
                if (i) now_q = now_q + (Q << 6);
                send(gen, now_q - 1000000, SMALL);
                wait_idle();
            end
            if (state != 3 || dut.fc != 3) $fatal(1, "FREQ not trained");
            held_trim = dut.freq;
            gen = 16'h101;
            now_q = now_q + (polarity < 0 ? -Q : Q);
            delayed_notice = notice;
            leaps_valid = notice;
            send(gen, now_q - 1000000, -SMALL);
            leaps_valid = 0;
            delayed_notice = 0;
            if (dut.ph != 6 || dut.fc != 1 || state != 3 || dut.mq != 0)
                $fatal(1, "passage between FREQ generations");
            wait_idle();
            if (dut.freq != held_trim || trim != held_trim - 32'd175921 ||
                corrected_at != now_q || !synced) $fatal(1, "FREQ hold on restart");
            for (i=2; i<=4; i=i+1) begin
                now_q = now_q + (Q << 6);
                send(gen, now_q - 1000000, -SMALL);
                wait_idle();
                if (dut.fc != i || state != (i == 4 ? 4 : 3))
                    $fatal(1, "bad FREQ count after restart");
            end
            if (dut.freq != 0 || trim != -32'd175921 || pulses)
                $fatal(1, "integration did not resume");
            $display("FREQ %0d %0d", polarity, notice);
        end
    endtask
    // If the snapshot moves to before corrected_at, elapsed modulo 2^48
    // must not be interpreted as over 900 seconds of persistence.
    task spike_backstep;
        reg [63:0] last_correction;
        begin
            init_case(6, 16'h100);
            send(gen, now_q - 1000000, SMALL);
            wait_idle();
            last_correction = corrected_at;
            now_q = now_q + (Q >> 1);
            send(gen, now_q - 1000000, Q);
            if (state != 2 || dut.ph != 0) $fatal(1, "first SPIK ignored incorrectly");
            gen = 16'h101;
            now_q = now_q - Q;
            send(gen, now_q - 1000000, Q);
            if (dut.ph != 0 || dut.slw || synced || trim || state != 2)
                $fatal(1, "premature STEPOUT after a backstep");
            now_q = last_correction + 899*Q;
            send(gen, now_q - 1000000, Q);
            if (dut.ph != 0 || dut.slw || synced || trim || state != 2)
                $fatal(1, "premature STEPOUT at 899 seconds");
            now_q = last_correction + 900*Q;
            send(gen, now_q - 1000000, Q);
            if (dut.ph != 6 || !dut.slw || dut.mq != 0) $fatal(1, "no STEPOUT at 900 seconds");
            wait_idle();
            if (trim != 32'd92233720 || synced || pulses || dut.freq != 0)
                $fatal(1, "bad persistent spike slew");
            $display("SPIK 900");
        end
    endtask
    // In IDLE a stale event must be consumed without starting an update or
    // a step, even if it is presented in exactly the leap transfer cycle.
    task idle_notice(input integer warmed, input integer arrival);
        integer i;
        reg [63:0] old_time, t4;
        reg [2:0] old_state;
        begin
            init_case(6, 16'h100);
            if (warmed) begin
                send(gen, now_q - 1000000, SMALL);
                wait_idle();
                now_q = now_q + (Q << 6);
                send(gen, now_q - 1000000, SMALL);
                wait_idle();
                if (trim == dut.freq || !synced) $fatal(1, "no active slew");
            end
            held_trim = dut.freq;
            must_hold = 1;
            old_time = corrected_at;
            old_state = state;
            t4 = now_q - 500000;
            // Command at 0, notice at 1, new snapshot at 10.
            for (i=1; i<=10; i=i+1) begin
                leaps_valid = (i == 1);
                if (i == 10) begin
                    gen = 16'h101;
                    now_q = now_q + Q;
                end
                if (i == arrival) send(16'h100, t4, PANIC);
                else tick();
                if (step_en || synced || dut.ph != 0 || state != old_state ||
                    corrected_at != old_time || trim != held_trim || dut.freq != held_trim)
                    $fatal(1, "unqualified event in idle at %0d, arrival %0d", i, arrival);
            end
            must_hold = 0;
            now_q = now_q + (Q << 6);
            send(gen, t4, -SMALL);
            if (dut.ph !== 6) $fatal(1, "idle restart failed");
            wait_idle();
            duplicate(gen, t4);
            if (!synced || dut.freq != held_trim || corrected_at != now_q ||
                trim != held_trim - 32'd175921 || pulses != 0)
                $fatal(1, "bad idle recovery");
            $display("IDLE %0d %0d", warmed, arrival);
        end
    endtask
`endif
    // 0 NSET, 1 FREQ, 2 SYNC, 3 SPIK return, 4 PANIC return, 5 SPIK slew.
    // 0 nominal, 1 advance, 2 retreat, 3 skip, 4 exhaustion.
    // 5/6 one notice about the current generation, delivered one cycle
    // after command. A +1/-1 s time change returns ten cycles after command.
    task scenario(input integer kind, input integer p, input integer mode, input integer pos);
        integer i, n, cyc, phase, bad, after, applied, lock, bad_freq, bad_mask;
        reg [63:0] poll_q, target, old_t4, delta;
        reg [15:0] start_epoch, next_epoch;
        reg [31:0] base_freq;
        reg [2:0] original;
        begin
            poll_q = Q << p;
            start_epoch = mode == 4 ? 16'h7fff : 16'h100;
            next_epoch = start_epoch + (mode == 3 ? 4 : 1);
            delta = (mode == 2 || mode == 6) ? -Q : mode == 3 ? 4*Q : Q;
            init_case(p, start_epoch);
            n = kind == 0 ? 0 : kind == 2 ? 5 : 2;
            for (i=0; i<n; i=i+1) begin
                send(gen, now_q - 1000000, SMALL);
                wait_idle();
                now_q = now_q + poll_q;
            end
            if (kind >= 3) begin
                send(gen, now_q - 1000000, kind == 4 ? PANIC : Q);
                wait_idle();
                now_q = now_q + (kind == 5 ? (901*Q) : poll_q);
            end
            original = state;
            target = kind == 5 ? Q : kind == 0 || kind == 2 || kind == 4 ? -NEG : NEG;
            old_t4 = now_q - 1000000;
            base_freq = dut.freq;
            send(gen, old_t4, target);
            if (dut.ph !== 6) $fatal(1, "test did not reach LOAD");
            bad = 0;
            after = 0;
            bad_freq = 0;
            bad_mask = 0;
            lock = 0;
            applied = mode > 4 ? pos + 9 : pos;
            phase = 0;
            // P = pop. First front below is P+1. A direct discontinuity
            // or an earlier leap notice arrives before the selected edge.
            // At FIN2+1 even a combinational trim leak would be consumed.
            for (cyc=1; cyc<=62+p; cyc=cyc+1) begin
                now_q = now_q + 172;
                if (mode != 0 && cyc == pos) begin
                    phase = dut.ph;
                    leaps_valid = mode > 4;
                    must_hold = leaps_valid;
                    held_trim = base_freq;
                    after = 1;
                end
                if (mode != 0 && cyc == applied) begin
                    now_q = now_q + delta;
                    gen = next_epoch;
                end
                tick();
                leaps_valid = 0;
                if (after && trim != base_freq) bad = bad + 1;
                if (after && dut.freq != base_freq) bad_freq = bad_freq + 1;
                if (after && synced) bad_mask = bad_mask + 1;
                if (after && cyc == pos) lock = synced;
                if (mode == 0 && (cyc < 50+p) != (dut.ph != 0))
                    $fatal(1, "unexpected nominal latency");
            end
            must_hold = 0;
            if (dut.ph != 0 || pulses) $fatal(1, "unexpected step or hang");
            $write("OBS %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d ",
                kind, p, mode, pos, phase, original, $signed(base_freq), $signed(dut.freq),
                $signed(dut.tr), $signed(trim), bad, state, synced, corrected_at);
            $write("%0d %0d %0d ", bad_freq, bad_mask, lock);
            // Old epoch or duplicate in the nominal control.
            duplicate(start_epoch, old_t4 + (mode == 0 ? 0 : 1));
            if (mode == 4) begin
                duplicate(gen, old_t4 + 2);
            end else begin
                now_q = now_q + poll_q;
                // The same T4 is admissible in a different generation.
                if (mode == 0) old_t4 = old_t4 + poll_q;
                send(gen, old_t4, -SMALL);
                if (dut.ph !== 6) $fatal(1, "fresh sample refused");
                wait_idle();
                if (corrected_at != now_q || !synced) $fatal(1, "failed to recover");
                duplicate(gen, old_t4);
            end
            if (pulses) $fatal(1, "unexpected step during recovery");
            $display("%0d %0d %0d %0d", $signed(dut.freq), $signed(trim), state, synced);
        end
    endtask
    integer k, p, m, front;
    initial begin
        acquisition(-1, 1);
        acquisition(1, 1);
        acquisition(-1, 4);
        acquisition(1, 4);
`ifdef LEAPS
        simultaneous(-1, 0);
        simultaneous(1, 0);
        simultaneous(-1, 1);
        simultaneous(1, 1);
        spike_backstep();
        for (k=0; k<=1; k=k+1)
            for (front=1; front<=10; front=front+1)
                idle_notice(k, front);
`endif
        for (k=0; k<=5; k=k+1)
            for (p=4; p<=10; p=p+1)
                if (k == 1 || p == 4 || p == 6 || p == 10) begin
                    scenario(k, p, 0, 0);
`ifdef LEAPS
                    for (m=1; m<=6; m=m+1)
`else
                    for (m=1; m<=4; m=m+1)
`endif
                        for (front=1; front<=50+p+(m>4); front=front+1)
                            scenario(k, p, m, front);
                end
    end
endmodule
