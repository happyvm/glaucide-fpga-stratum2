// SPDX-License-Identifier: Apache-2.0
// Emits two complete load-test snapshots for tools/ntpperf/test_uart_load.py.
`timescale 1ns/1ps
module arty_debug_samples_tb;
    localparam integer EVENTS = 26;
    localparam integer STATUS_WORDS = 18;
    localparam integer BYTES = 4 + 9 * (EVENTS + STATUS_WORDS);
    localparam integer BIT_NS = 20;
    reg clk = 0, rst = 1;
    reg [364:0] sample_data = 0;
    reg [437:0] stat_data = 0;
    reg [493:0] servo_data = 0;
    reg [2:0] fire = 0;
    reg [25:0] events = 0;
    wire [543:0] snapshot;
    wire tx;
    always #1 clk = ~clk;
    arty_debug_samples monitor (
        .clk(clk), .rst(rst),
        .sample_fire(fire[2]), .stat_fire(fire[1]), .servo_fire(fire[0]),
        .sample_data(sample_data), .stat_data(stat_data), .servo_data(servo_data),
        .snapshot(snapshot)
    );
    arty_debug_uart #(.CLOCK_HZ(1000000), .BAUD(100000), .REPORT_CYCLES(44000),
                      .EVENTS(EVENTS), .STATUS_WORDS(STATUS_WORDS)) uart (
        .clk(clk), .rst(rst), .phy(3'b111), .events(events),
        .status({snapshot, 32'h00100000}), .tx(tx)
    );

    task read_line;
        integer i, j;
        reg [7:0] ch;
        begin
            for (i = 0; i < BYTES; i = i+1) begin
                @(negedge tx);
                #(BIT_NS/2);
                if (tx !== 0) $fatal(1, "bad start");
                for (j = 0; j < 8; j = j+1) begin
                    #(BIT_NS);
                    ch[j] = tx;
                end
                #(BIT_NS);
                if (tx !== 1) $fatal(1, "bad stop");
                if ((i == BYTES - 1) != (ch == 10)) $fatal(1, "bad line length");
                $write("%c", ch);
            end
        end
    endtask
    initial begin
        repeat (4) @(negedge clk);
        rst = 0;
        read_line;
        @(negedge clk);
        // Each transaction has a different peer/epoch and value. The
        // dispersion words must not be mistaken for delay or jitter.
        sample_data = {1'b1, 2'd2, -64'sd2147483648, 64'h100000000, 234'd0};
        stat_data = {1'b0, 2'd1, 1'b1, 64'h40000000, 64'h20000000,
                     64'hdeadbeef, 64'h10000000, 178'd0};
        servo_data = {1'b1, 1'b1, 2'd3, -64'sd1073741824, 64'h8000000, 362'd0};
        fire = 3'b100;
        events = 26'h9;
        @(negedge clk);
        fire = 3'b010;
        events = 26'h4;
        @(negedge clk);
        fire = 3'b001;
        events = 26'h1;
        @(negedge clk);
        fire = 0;
        events = 0;
        sample_data = 0;
        stat_data = 0;
        servo_data = 0;
        read_line;
        $finish;
    end
    initial #400000 $fatal(1, "UART timeout");
endmodule
