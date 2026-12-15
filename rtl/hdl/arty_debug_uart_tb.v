// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module arty_debug_uart_tb;
    localparam integer BIT_NS = 434 * 20;
    reg clk = 0;
    reg rst = 1;
    reg [2:0] phy = 3'b101;
    reg [9:0] events = 0;
    wire tx;
    always #10 clk = ~clk;
    arty_debug_uart #(.REPORT_CYCLES(500_000)) dut (
        .clk(clk), .rst(rst), .phy(phy), .events(events), .tx(tx)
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

    task expect_line(input [94*8-1:0] expected);
        reg [7:0] value;
        integer index;
        begin
            for (index = 93; index >= 0; index = index - 1) begin
                receive_byte(value);
                if (value !== expected[8*index +: 8])
                    $fatal(1, "byte %0d: got %02x, expected %02x",
                        93-index, value, expected[8*index +: 8]);
            end
        end
    endtask

    integer event_index, count;
    initial begin
        repeat (4) @(negedge clk);
        if (tx !== 1) $fatal(1, "UART idle is not high");
        rst = 0;
        for (event_index = 0; event_index < 10; event_index = event_index + 1)
            for (count = 0; count <= event_index; count = count + 1) begin
                events = 10'b1000000000 >> event_index;
                @(negedge clk);
            end
        events = 0;
        expect_line({"D 5 00000001 00000002 00000003 00000004 00000005",
                    " 00000006 00000007 00000008 00000009 0000000A", 8'h0a});
        @(negedge clk);
        phy = 3'b111;
        events = 10'b1000000001;
        @(negedge clk);
        events = 0;
        expect_line({"D 7 00000002 00000002 00000003 00000004 00000005",
                    " 00000006 00000007 00000008 00000009 0000000B", 8'h0a});
        $display("PASS: UART framing, PHY state and cumulative counters");
        $finish;
    end
    initial #31000000 $fatal(1, "UART timeout");
endmodule
