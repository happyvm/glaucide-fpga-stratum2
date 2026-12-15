// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module arty_debug_uart_tb;
    localparam integer BIT_NS = 434 * 20;
    localparam integer EVENTS = 16;
    localparam integer LINE_BYTES = 4 + 9 * (EVENTS + 1);
    reg clk = 0;
    reg rst = 1;
    reg [2:0] phy = 3'b101;
    reg [EVENTS-1:0] events = 0;
    reg [31:0] status = 32'h10203040;
    wire tx;
    always #10 clk = ~clk;
    arty_debug_uart #(.REPORT_CYCLES(750_000), .EVENTS(EVENTS)) dut (
        .clk(clk), .rst(rst), .phy(phy), .events(events), .status(status), .tx(tx)
    );

    task receive_byte(output reg [7:0] value);
        integer index;
        begin
            @(negedge tx);
            #(BIT_NS/2);
            if (tx !== 0) $fatal(1, "invalid UART start bit");
            for (index = 0; index < 8; index = index + 1) begin
                #(BIT_NS);
                value[index] = tx;
            end
            #(BIT_NS);
            if (tx !== 1) $fatal(1, "invalid UART stop bit");
        end
    endtask

    task expect_line(input [LINE_BYTES*8-1:0] expected);
        reg [7:0] value;
        integer index;
        begin
            for (index = LINE_BYTES-1; index >= 0; index = index - 1) begin
                receive_byte(value);
                if (value !== expected[8*index +: 8])
                    $fatal(1, "byte %0d: got %02x, expected %02x",
                        LINE_BYTES-1-index, value, expected[8*index +: 8]);
            end
        end
    endtask

    integer event_index, count;
    initial begin
        repeat (4) @(negedge clk);
        if (tx !== 1) $fatal(1, "UART idle is not high");
        rst = 0;
        for (event_index = 0; event_index < EVENTS; event_index = event_index + 1)
            for (count = 0; count <= event_index; count = count + 1) begin
                events = 16'h8000 >> event_index;
                @(negedge clk);
            end
        events = 0;
        expect_line({"D 5 00000001 00000002 00000003 00000004 00000005",
                    " 00000006 00000007 00000008 00000009 0000000A",
                    " 0000000B 0000000C 0000000D 0000000E 0000000F 00000010 10203040", 8'h0a});
        @(negedge clk);
        phy = 3'b111;
        status = 32'ha1b2c3d4;
        events = 16'h8001;
        @(negedge clk);
        events = 0;
        expect_line({"D 7 00000002 00000002 00000003 00000004 00000005",
                    " 00000006 00000007 00000008 00000009 0000000A",
                    " 0000000B 0000000C 0000000D 0000000E 0000000F 00000011 A1B2C3D4", 8'h0a});
        $display("PASS: UART framing, PHY state and cumulative counters");
        $finish;
    end
    initial #46000000 $fatal(1, "UART timeout");
endmodule
