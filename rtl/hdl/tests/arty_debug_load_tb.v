// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module arty_debug_load_tb;
    reg clk_net = 0, clk_rx = 0, clk_tx = 0;
    always #10 clk_net = ~clk_net;
    always #20 clk_rx = ~clk_rx;
    always #21 clk_tx = ~clk_tx;

    reg rst = 1;
    reg rx_sfd = 0, tx_sfd = 0, underrun = 0;
    reg fire = 0, last = 0;
    reg [7:0] stratum = 0;
    wire [5:0] events;
    integer counts [0:5];
    integer i;

    arty_debug_load dut (
        .clk_net(clk_net), .rst_net(rst),
        .clk_rx(clk_rx), .rst_rx(rst), .rx_sfd(rx_sfd),
        .clk_tx(clk_tx), .rst_tx(rst), .tx_sfd(tx_sfd), .tx_underrun(underrun),
        .reply_fire(fire), .reply_last(last), .reply_stratum(stratum),
        .events(events)
    );

    always @(posedge clk_net)
        if (!rst)
            for (integer n = 0; n < 6; n = n + 1)
                if (events[n]) counts[n] = counts[n] + 1;

    task send_reply(input [7:0] header_stratum);
        begin
            @(negedge clk_net);
            stratum = header_stratum;
            repeat (3) @(negedge clk_net); // Header present with no handshake.
            fire = 1;
            @(negedge clk_net);
            stratum = 0; // A payload word must not look like a second RATE.
            @(negedge clk_net);
            fire = 0;
            repeat (2) @(negedge clk_net);
            last = 1;
            fire = 1;
            @(negedge clk_net);
            last = 0;
            fire = 0;
        end
    endtask

    initial begin
        for (i = 0; i < 6; i = i + 1) counts[i] = 0;
        #101 rst = 0;
        fork
            begin
                repeat (2) begin
                    @(negedge clk_rx) rx_sfd = 1;
                    @(negedge clk_rx) rx_sfd = 0;
                    repeat (50) @(negedge clk_rx);
                end
            end
            begin
                @(negedge clk_tx) tx_sfd = 1;
                @(negedge clk_tx) tx_sfd = 0;
                repeat (9) @(negedge clk_tx);
                underrun = 1;
                @(negedge clk_tx) underrun = 0;
            end
            begin
                send_reply(2);
                send_reply(0);
                send_reply(16);
            end
        join
        repeat (6) @(negedge clk_net);
        if (counts[5] != 2 || counts[4] != 1 || counts[3] != 1
            || counts[2] != 1 || counts[1] != 1 || counts[0] != 1)
            $fatal(1, "wrong RX, TX, underrun or response counts");
        $display("PASS: load counters across MII domains and reply stalls");
        $finish;
    end
endmodule
