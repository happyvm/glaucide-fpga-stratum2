// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module compare;
    localparam W = `WIDTH;
    reg clk=0, rst=0, offer=0, take=0;
    reg [W-1:0] data=0;
    wire a_ready, b_ready, a_valid, b_valid;
    wire [W-1:0] a, b;
    arty_top_txhdl_chan #(.W(W)) gold(clk,rst,data,offer,a_ready,a,a_valid,take);
    `CANDIDATE trial(.clk(clk), .rst(rst), .tx_data(data), .tx_valid(offer),
        .tx_ready(b_ready), .rx_data(b), .rx_valid(b_valid), .rx_ready(take));
    integer seed=32'h6147a33, cycle, k;
    reg [23:0] seen=0;
    task check;
        begin
            if ({a_ready,a_valid,a} !== {b_ready,b_valid,b} || ^{a_ready,a_valid,a} === 1'bx)
                $fatal(1,"W=%0d mismatch at cycle %0d, reset=%b, offer=%b, take=%b",
                       W, cycle, rst, offer, take);
        end
    endtask
    initial begin
        #200; // Allow the vendor power-up reset to complete before the first edge.
        check();
        for (cycle=0; cycle<8192; cycle=cycle+1) begin
            for (k=0;k<W;k=k+32)
                data=(data<<32) | $unsigned($random(seed));
            {rst,offer,take}=$random(seed);
            if (cycle%4!=3) rst=0;
            #9;
            check();
            seen[8*(a_valid + (a_ready ? 0 : 1)) + {rst,offer,take}]=1;
            #1; clk=1;
            #9; check();
            #1; clk=0;
        end
        if (seen!==24'hffffff) $fatal(1,"missing occupancy/control class %h",seen);
        $display("PASS %0d %0d 24", W, cycle);
        $finish;
    end
endmodule
