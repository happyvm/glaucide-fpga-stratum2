// SPDX-License-Identifier: Apache-2.0
// Feed the original RTL and candidate the same changing inputs. Observe TX
// after every rising edge, including all idle, start, data and stop cycles.
`timescale 1ns/1ps
module compare #(
    parameter integer E = 32, S = 45,
    parameter integer HZ = 50_000_000, BAUD = 115200, PERIOD = HZ,
    parameter integer INTERRUPT = 0
);
    localparam integer BYTES = 4 + 9 * (E + S);
    localparam integer TICKS = 10 * ((HZ + BAUD/2) / BAUD) + 1;
    localparam integer BUSY = BYTES * TICKS;
    localparam integer GAP = (BUSY / PERIOD + 1) * PERIOD;
    reg clk = 0, rst = 1;
    reg [31:0] random_word = 32'h8a423dc5;
    reg [S*32-1:0] status = 0;
    wire [E-1:0] events = random_word[E-1:0];
    wire [2:0] phy = random_word[29:27];
    wire a, b;
    arty_debug_uart_ref #(HZ, BAUD, PERIOD, E, S) baseline(clk,rst,phy,events,status,a);
    arty_debug_uart #(HZ, BAUD, PERIOD, E, S) candidate(clk,rst,phy,events,status,b);

    integer cycles = 0, starts = 0, bytes_sent = 0;
    task automatic tick;
        begin
            random_word = {random_word[30:0],
                random_word[31]^random_word[21]^random_word[1]^random_word[0]};
            status = (status << 32) | {{(S*32-32){1'b0}}, random_word};
            #1;
            if (!rst && baseline.start_report) starts = starts + 1;
            if (!rst && baseline.active && baseline.bits_left == 0) begin
                if (baseline.next_byte !== candidate.next_byte || ^candidate.next_byte === 1'bx)
                    $fatal(1, "byte mismatch before cycle %0d index %0d", cycles+1, baseline.index);
                bytes_sent = bytes_sent + 1;
            end
            clk = 1;
            #1;
            cycles = cycles + 1;
            if ((a !== b) || (a !== 0 && a !== 1))
                $fatal(1, "TX mismatch at cycle %0d (%b vs %b)", cycles, a, b);
            clk = 0;
        end
    endtask
    initial begin
        repeat (3) tick();
        rst = 0;
        if (INTERRUPT != 0) begin
            repeat (PERIOD + INTERRUPT) tick();
            rst = 1;
            repeat (2) tick();
            starts = 0;
            bytes_sent = 0;
            rst = 0;
        end
        // Two full lines after the final reset, even if a deadline occurs
        // during the last byte. Check length independently of the RTL.
        repeat (PERIOD + GAP + BUSY) tick();
        if (starts != 2 || bytes_sent != 2*BYTES || a !== 1 || baseline.bits_left != 0)
            $fatal(1, "incomplete lines: starts=%0d bytes=%0d", starts, bytes_sent);
        $display("PASS E=%0d S=%0d Hz=%0d baud=%0d period=%0d interrupt=%0d cycles=%0d complete_bytes=%0d",
                 E,S,HZ,BAUD,PERIOD,INTERRUPT,cycles,bytes_sent);
        $finish;
    end
endmodule
