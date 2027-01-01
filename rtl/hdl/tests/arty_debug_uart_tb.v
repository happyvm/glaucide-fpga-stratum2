// SPDX-License-Identifier: Apache-2.0
// Check every bit against the input history, including report deadlines
// during transmission, a mid-line reset and the first line after reset.
`timescale 1ns/1ps
module arty_debug_uart_tb;
    wire full, standard, rapid, adjacent, sfd;
    uart_case #(32, 27, 17000) load(full);
    // SFD adds 18 words. Allow the next capture immediately after byte 697.
    uart_case #(32, 45, 697 * 31 + 1) latency(sfd);
    uart_case #(16, 1, 1500) normal(standard);
    uart_case #(2, 1, 1) busy(rapid);
    // 31 bytes * 31 cycles per byte + 1 = earliest possible new snapshot.
    uart_case #(1, 2, 962) consecutive(adjacent);
    initial begin
        wait (full && standard && rapid && adjacent && sfd);
        $display("PASS UART snapshots");
        $finish;
    end
    initial #1500000 $fatal(1, "UART timeout");
endmodule

module uart_case #(parameter E=32, S=27, PERIOD=17000) (output reg done=0);
    localparam N = E + S, BYTES = 4 + 9 * N, BIT_TICKS = 3;
    localparam BYTE_TICKS = 10 * BIT_TICKS + 1;
    reg clk=0, rst=1;
    reg [2:0] phy=0, prev_phy, saved_phy;
    reg [E-1:0] events=0, prev_events;
    reg [32*S-1:0] status=0, prev_status;
    reg [32*E-1:0] counts;
    reg [32*N-1:0] snapshot;
    wire tx;
    always #5 if (!done) clk = ~clk;
    arty_debug_uart #(.CLOCK_HZ(300000), .BAUD(100000), .REPORT_CYCLES(PERIOD),
                      .EVENTS(E), .STATUS_WORDS(S)) dut(clk, rst, phy, events, status, tx);

    integer t, j, elapsed, line_start, pos, symbol, field, digit, lines;
    reg [7:0] ch;
    reg [9:0] frame;
    reg expected;
    always @(negedge clk) begin
        phy = phy + 1;
        events = $random;
        // Change every word on every cycle, with distinct adjacent values.
        status = {status, $random};
    end
    initial begin
        repeat (3) @(negedge clk);
        rst = 0;
        repeat (PERIOD + 107) @(negedge clk);
        rst = 1;
        repeat (2) @(negedge clk);
        rst = 0;
    end
    always @(posedge clk) begin
        expected = 1;
        if (rst) begin
            t = 0; lines = 0; line_start = -1;
            counts = 0; prev_phy = 0; prev_status = 0; prev_events = 0;
        end else if (!done) begin
            t = t + 1;
            if (t % PERIOD == 0 && line_start < 0) begin
                snapshot = {counts, prev_status};
                saved_phy = prev_phy;
                line_start = t + 1;
            end
            for (j=0; j<E; j=j+1)
                if (prev_events[j]) counts[j*32+:32] = counts[j*32+:32] + 1;
            prev_events = events; prev_status = status; prev_phy = phy;
            if (line_start >= 0 && t >= line_start) begin
                elapsed = t - line_start;
                pos = elapsed / BYTE_TICKS;
                symbol = (elapsed % BYTE_TICKS) / BIT_TICKS;
                if (pos == 0) ch = "D";
                else if (pos == 2) ch = "0" + saved_phy;
                else if (pos == BYTES-1) ch = 10;
                else if (pos < 4 || (pos - 4) % 9 == 8) ch = " ";
                else begin
                    field = (pos - 4) / 9;
                    digit = snapshot[32*(N-field)-1-4*((pos-4)%9) -: 4];
                    ch = digit < 10 ? "0" + digit : "A" + digit - 10;
                end
                frame = {1'b1, ch, 1'b0};
                if (symbol < 10) expected = frame[symbol];
                if (elapsed == BYTES * BYTE_TICKS - 1) begin
                    line_start = -1;
                    lines = lines + 1;
                end
            end
        end
        #1;
        if (!done && tx !== expected)
            $fatal(1, "period %0d cycle %0d got %b expected %b", PERIOD, t, tx, expected);
        if (lines == 3) done = 1;
    end
endmodule
