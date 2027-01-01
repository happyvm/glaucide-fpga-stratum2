// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module compare;
    reg clk=0, rst=1, offer=0, valid=0, grant=0, take=0;
    reg [351:0] req=0;
    reg [37:0] data=0;
    reg [31:0] local_ip=0;
    wire ar,ap,aq,av,br,bp,bq,bv;
    wire [37:0] ad,bd;
`ifdef IPV4
    wire [103:0] ah,bh;
    gold a(rst,clk,rst,req[127:0],offer,ar,data,valid,ap,local_ip,ah,aq,grant,ad,av,take);
    arty_top_core_udp4_tx b(rst,clk,rst,req[127:0],offer,br,data,valid,bp,local_ip,bh,bq,grant,bd,bv,take);
`else
    wire [335:0] ah,bh;
    gold a(rst,clk,rst,req,offer,ar,data,valid,ap,ah,aq,grant,ad,av,take);
    arty_top_core_udp6_tx b(rst,clk,rst,req,offer,br,data,valid,bp,bh,bq,grant,bd,bv,take);
`endif
    integer seed=32'h67ab505, cycle=0, i, j, count, hits=0, blocked=0, full=0, ends=0;
    task check;
        if ({ar,ap,ah,aq,ad,av} !== {br,bp,bh,bq,bd,bv} || ^{ar,ap,ah,aq,ad,av} === 1'bx)
            $fatal(1,"UDP mismatch at cycle %0d, state %d offset %d",cycle,a.st,a.oc);
    endtask
    task step;
        begin
            #9; check();
            if (!rst && a.wr && a.n[6:2]==a.sl0[6:2]) hits=hits+1;
            if (!rst && a.is_out && !take) blocked=blocked+1;
            if (!rst && a.take_p && a.full) full=full+1;
            if (!rst && av && ad[1]) ends=ends+1;
            #1; clk=1; #9; check(); #1; clk=0; cycle=cycle+1;
        end
    endtask
    initial begin
        // Drive a real transition on all data pins during global reset for UNISIM LUT models.
        #10; req=~req; data=~data; local_ip=~local_ip;
        #10; req=0; data=0; local_ip=0;
        #180; step(); rst=0;
        for (i=0;i<160;i=i+1) begin
            count = i%34+1;
            for (j=0;j<11;j=j+1) req=(req<<32)|$unsigned($random(seed));
            req[15:0]=4*count;
            local_ip=$random(seed);
            offer=1; step(); offer=0;
            for (j=1;j<=count;j=j+1) begin
                data={$random(seed),4'hf,j==count,1'b0};
                if (j==count && i%5==1) data[5:2]=4'hc;
                if (j==count && i%7==3) data[0]=1;
                valid=1; step(); valid=0;
            end
            while (!a.is_idle) begin
                grant=$random(seed); take=$random(seed);
                step();
                if (cycle>30000) $fatal(1,"no forward progress");
            end
        end
        repeat (4096) begin
            {offer,valid,grant,take}=$random(seed);
            data={$random(seed),6'h3e};
            rst=($random(seed)%31)==0;
            step();
        end
        if (!hits || !blocked || !full || ends<160) $fatal(1,"coverage");
        $display("PASS UDP %0d %0d %0d %0d %0d",cycle,hits,blocked,full,ends);
        $finish;
    end
endmodule
