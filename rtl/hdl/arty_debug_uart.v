// SPDX-License-Identifier: Apache-2.0
// Cumulative bring-up counters. The UART has no input and never stalls the datapath.
module arty_debug_uart #(
    parameter integer CLOCK_HZ = 50_000_000,
    parameter integer BAUD = 115200,
    parameter integer REPORT_CYCLES = CLOCK_HZ,
    parameter integer EVENTS = 10,
    parameter integer STATUS_WORDS = 1
) (
    input wire clk,
    input wire rst,
    input wire [2:0] phy,
    input wire [EVENTS-1:0] events,
    input wire [32 * STATUS_WORDS-1:0] status,
    output wire tx
);
    localparam integer BIT_CYCLES = (CLOCK_HZ + BAUD / 2) / BAUD;
    localparam integer TIMER_BITS = $clog2(REPORT_CYCLES + 1);
    localparam integer BAUD_BITS = $clog2(BIT_CYCLES + 1);
    localparam integer FIELDS = EVENTS + STATUS_WORDS;
    localparam integer LINE_BYTES = 4 + 9 * FIELDS;
    localparam integer INDEX_BITS = $clog2(LINE_BYTES);

    reg [EVENTS-1:0] events_q;
    reg [2:0] phy_q, phy_snapshot;
    reg [32 * STATUS_WORDS-1:0] status_q;
    wire [32 * EVENTS-1:0] counts;
    genvar i;
    generate for (i = 0; i < EVENTS; i = i + 1) begin : counters
        reg [31:0] count;
        always @(posedge clk) begin
            if (rst) count <= 0;
            else if (events_q[EVENTS-1-i]) count <= count + 1'b1;
        end
        assign counts[32 * (EVENTS-i) - 1 -: 32] = count;
    end endgenerate

    reg [TIMER_BITS-1:0] timer;
    reg [32 * FIELDS-1:0] remaining;
    reg [INDEX_BITS-1:0] index;
    reg [3:0] column;
    reg active;
    reg [BAUD_BITS-1:0] baud_timer;
    reg [3:0] bits_left;
    reg [9:0] serial;
    wire [3:0] digit = index == 2 ? {1'b0, phy_snapshot} : remaining[32 * FIELDS-1 -: 4];
    wire [7:0] hex = digit < 10 ? 8'h30 + digit : 8'h41 + digit - 8'd10;
    reg [7:0] next_byte;
    always @* begin
        if (index == 0) next_byte = "D";
        else if (index == 1 || index == 3) next_byte = " ";
        else if (index == LINE_BYTES-1) next_byte = 8'h0a;
        else if (index > 3 && column == 8) next_byte = " ";
        else next_byte = hex;
    end
    assign tx = serial[0];

    always @(posedge clk) begin
        if (rst) begin
            events_q <= 0;
            phy_q <= 0;
            status_q <= 0;
            phy_snapshot <= 0;
            timer <= 0;
            remaining <= 0;
            index <= 0;
            column <= 0;
            active <= 0;
            baud_timer <= 0;
            bits_left <= 0;
            serial <= 10'h3ff;
        end else begin
            events_q <= events;
            phy_q <= phy;
            status_q <= status;
            if (timer == REPORT_CYCLES-1) begin
                timer <= 0;
                if (!active && bits_left == 0) begin
                    remaining <= {counts, status_q};
                    phy_snapshot <= phy_q;
                    active <= 1;
                    index <= 0;
                    column <= 0;
                end
            end else timer <= timer + 1'b1;

            if (bits_left != 0) begin
                if (baud_timer == 0) begin
                    serial <= {1'b1, serial[9:1]};
                    bits_left <= bits_left - 1'b1;
                    baud_timer <= BIT_CYCLES-1;
                end else baud_timer <= baud_timer - 1'b1;
            end else if (active) begin
                serial <= {1'b1, next_byte, 1'b0};
                bits_left <= 10;
                baud_timer <= BIT_CYCLES-1;
                if (index == LINE_BYTES-1) active <= 0;
                else index <= index + 1'b1;
                if (index > 3) begin
                    if (column == 8) column <= 0;
                    else begin
                        column <= column + 1'b1;
                        remaining <= remaining << 4;
                    end
                end
            end
        end
    end
endmodule
