// SPDX-License-Identifier: Apache-2.0
// Compare both generated selectors on every cycle, including invalid cycles.
`timescale 1ns/1ps
module compare;
    reg clk = 0, reset = 1, send = 0, ready = 1;
    reg [452:0] stats = 0;
    reg [63:0] now = 0;
    reg [2:0] sources = 0;
    localparam [127:0] IDS = 128'hcb007107c6336404b70a6091c0000263;
    wire accept_a, accept_b, valid_a, valid_b;
    wire [508:0] data_a, data_b;
    gold a(reset, clk, reset, stats, send, accept_a, now, sources, IDS, data_a, valid_a, ready);
    trial b(reset, clk, reset, stats, send, accept_b, now, sources, IDS, data_b, valid_b, ready);

    reg took, emitted;
    reg [508:0] sampled;
    integer cycles = 0, events = 0, scenarios = 0, stalled = 0, longest = 0;
    integer cluster = 0, combine = 0, starts = 0;
    task automatic tick;
        begin
            #1;
            if ({accept_a,valid_a,data_a} !== {accept_b,valid_b,data_b} ||
                ^{accept_a,valid_a,data_a} === 1'bx)
                $fatal(1, "output mismatch or unknown at cycle %0d", cycles);
            if (a.st !== b.st) $fatal(1, "phase mismatch at %0d", cycles);
`ifdef JITTER
            if (b.jcode0 !== {|a.jit0[63:34],a.jit0[33:0]} ||
                b.jcode1 !== {|a.jit1[63:34],a.jit1[33:0]} ||
                b.jcode2 !== {|a.jit2[63:34],a.jit2[33:0]} ||
                b.jcode3 !== {|a.jit3[63:34],a.jit3[33:0]})
                $fatal(1, "jitter encoding at %0d", cycles);
`elsif REM
            if ((a.st == 10 || a.st == 13 || a.st == 14) && a.dr !== b.sr[33:0])
                $fatal(1, "divider remainder at %0d", cycles);
            if (a.st == 15 && a.sr !== b.sr) $fatal(1, "root remainder at %0d", cycles);
`elsif SQUARE
            if ((a.st == 5 || a.st == 6) && a.maxs !== b.maxs)
                $fatal(1, "cluster maximum at %0d", cycles);
            if (((a.st == 11 && a.ms != 0) || a.st == 13 || a.st == 14) && a.sq !== b.maxs[67:0])
                $fatal(1, "saved square at %0d", cycles);
`else
            if (a.st == 5 && a.acc !== b.jj[69:0]) $fatal(1, "cluster sum at %0d", cycles);
`endif
            if (a.st >= 9 && a.st <= 13 && a.jj !== b.jj) $fatal(1, "jitter sum at %0d", cycles);
            if (a.clu_w) cluster = cluster + 1;
            if (a.cmb_j) combine = combine + 1;
            if (accept_a && !reset) starts = starts + 1;
            if (a.st == 16 && !ready) stalled = stalled + 1;
            took = accept_a;
            emitted = valid_a;
            sampled = data_a;
            clk = 1;
            #1;
            clk = 0;
            cycles = cycles + 1;
        end
    endtask

    integer f, count, new_case, elapsed, pause, mode;
    reg [508:0] expected;
    initial begin
        if (!$value$plusargs("stall=%d", mode)) $fatal(1, "missing stall mode");
        f = $fopen("events.txt", "r");
        if (!f) $fatal(1, "missing events");
        tick();
        count = $fscanf(f,"%d %d %h %h %h", new_case, sources, now, stats, expected);
        while (count == 5) begin
            if (new_case) begin
                reset = 1;
                tick();
                reset = 0;
                scenarios = scenarios + 1;
            end
            send = 1;
            tick();
            if (!took) $fatal(1, "input refused at %0d", cycles);
            send = 0;
            elapsed = 1;
            while (a.st != 16) begin
                tick();
                elapsed = elapsed + 1;
                if (elapsed > 545) $fatal(1, "event timeout");
            end
            if (elapsed > longest) longest = elapsed;
            pause = mode ? 1 + (events % 23) : 0;
            ready = 0;
            repeat (pause) begin
                tick();
                if (emitted || sampled !== expected) $fatal(1, "stalled result %0d", events);
            end
            ready = 1;
            tick();
            if (!emitted || sampled !== expected) $fatal(1, "wrong result %0d", events);
            events = events + 1;
            count = $fscanf(f,"%d %d %h %h %h", new_case, sources, now, stats, expected);
        end
        if (!$feof(f) || starts != events || events < 1000 || scenarios < 300 ||
            !cluster || !combine || longest != 545 || (mode && !stalled))
            $fatal(1, "insufficient coverage or unexpected input");
        $display("PASS stalls=%0d scenarios=%0d events=%0d cycles=%0d stalled=%0d longest=%0d cluster=%0d jitter=%0d",
                 mode,scenarios,events,cycles,stalled,longest,cluster,combine);
        $finish;
    end
endmodule
