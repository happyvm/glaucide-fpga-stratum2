// SPDX-License-Identifier: Apache-2.0
// Local product of the generated arbiter, Ethernet, three clock domains and MII.
`timescale 1ns/1ps
module wire_service;
    reg clk_net=0, clk=0, clk_tx=0, run=1, rst=1;
    wire rst_tx=rst, rst_net=rst;
    always #10 clk_net = !clk_net;
    always #5 clk = !clk;
    integer phase;
    initial begin
        if (!$value$plusargs("phase=%d",phase)) $fatal(1,"phase");
        #(phase);
        forever begin
            #20;
            if (run) clk_tx = !clk_tx;
        end
    end
    wire [47:0] local_mac=48'h020000aabbcc;
    wire compare=0, bench_real_time=0, reserve=0, st_tx_ready=1;
    reg [95:0] fast_time=0;
    wire [139:0] st_tx_data;
    wire [15:0] body_len;
    wire [3:0] txd;
    wire debug_sfd_toggle;
    wire [32:0] debug_sfd_sample;
    wire st_tx_valid, tx_sfd, tx_underrun, tx_mute, tx_en, arp_grant, finished;

    function automatic integer length(input integer id);
        if (id<64) length=28;
        else if (id==69 || id==83) length=1511;
        else if (id%8<4) length=1500-id%4;
        else length=42+id%8;
    endfunction
    function automatic [7:0] octet(input integer id, input integer index);
        octet=id*13+index*29;
    endfunction
    genvar i;
    wire [2:0] grant, take;
    wire [63:0] head[0:2];
    wire [37:0] data[0:2];
    wire [2:0] request, sending;
    // NETLIST
    // Port 3 is tied idle as in TopSplit32. The first grant after reset is 1.
    for (i=0;i<3;i=i+1) begin: src
        integer id=(i+2)%3, active=0, offset=0;
        reg busy=0;
        wire [31:0] left=length(active)-offset;
        wire [3:0] keep=left==1 ? 8 : left==2 ? 12 : left==3 ? 14 : 15;
        wire drop=active==67 || active==76 || active==94;
        assign request[i]=id<96 && !busy;
        assign head[i]={40'h0200000000,id[7:0],16'h88b5};
        assign data[i]={octet(active,offset),octet(active,offset+1),
                        octet(active,offset+2),octet(active,offset+3),
                        keep,left<=4,left<=4 && drop};
        assign sending[i]=busy;
        always @(posedge clk_net) if (!rst) begin
            if (grant[i]) begin
                $display("G %0d %0d %0d",$time,i,id);
                id<=id+3;
                active<=id;
                offset<=0;
                busy<=1;
            end
            if (take[i]) begin
                if (left<=4) busy<=0;
                offset<=offset+4;
            end
        end
    end
    integer frames=0, stamps=0, aborted=0, blocked=0;
    always @(posedge clk) if (!rst) begin
        fast_time<=fast_time+96'd184467440737;
        if (tx_path.store.commit) $display("C %0d",$time);
        if (tx_path.store.take && tx_path.store.abort_in) aborted<=aborted+1;
        if (tx_path.store.full && fast_words_rx_valid) blocked<=blocked+1;
        if (st_tx_valid) stamps<=stamps+1;
    end
    reg prev=0;
    always @(negedge clk_tx) if (!rst) begin
        if (tx_en===1'b1) $display("D %0d %x",$time,txd);
        else if (tx_en!==1'b0) $fatal(1,"unknown enable");
        if (tx_underrun!==0 || tx_mute!==0) $fatal(1,"TX fault");
        if (prev && !tx_en) frames<=frames+1;
        prev<=tx_en;
    end
    initial begin
        repeat (8) @(negedge clk_tx);
        run=0;
        @(negedge clk_net);
        #0.1 rst=0;
        wait (tx_path.store.full && tx_path.store.cookie_full);
        repeat (60) @(negedge clk);
        if (blocked==0 || stamps!=0) $fatal(1,"missing stall");
        $display("R %0d",$time);
        #0.1 run=1;
        wait (frames==91 && stamps==91);
        repeat (80) @(negedge clk_tx);
        if (frames!=91 || stamps!=91 || aborted!=5 || tx_path.store.used!=0 ||
            tx_path.store.depth!=0 || tx_path.store.unres || tx_path.store.pend ||
            request || sending || tx_en) $fatal(1,"end state");
        $display("B %0d",blocked);
        $finish;
    end
    initial begin
        #5000000;
        $fatal(1,"deadline frames=%0d stamps=%0d aborts=%0d",frames,stamps,aborted);
    end
endmodule
