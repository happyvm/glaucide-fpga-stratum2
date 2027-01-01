// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module compare;
    reg clk=0, reset=1, sample=0, miss=0, ready=1;
    reg [379:0] data=0;
    reg [18:0] loss=0;
    localparam [95:0] LOCAL=96'h9e6f800076474715c000020a;
    localparam [127:0] PEERS=128'hcb007107c6336404b70a6091c0000263;
    wire asr,amr,av,bsr,bmr,bv;
    wire [452:0] ad,bd;
    gold a(reset,clk,reset,data,sample,asr,loss,miss,amr,LOCAL,PEERS,ad,av,ready);
    trial b(reset,clk,reset,data,sample,bsr,loss,miss,bmr,LOCAL,PEERS,bd,bv,ready);

    integer mode,f,n,kind,events=0,cycles=0,squares=0,stalls=0,refreshes=0;
    integer start_cycle,elapsed,longest=0;
    reg [452:0] expected;
    reg [379:0] stimulus;
    task automatic tick;
        begin
            #1;
            if ({asr,amr,av,ad} !== {bsr,bmr,bv,bd} || ^{asr,amr,av,ad} === 1'bx)
                $fatal(1,"output mismatch or unknown at %0d",cycles);
`ifndef OUTPUTS_ONLY
            if (a.st !== b.st) $fatal(1,"phase at %0d",cycles);
            if (a.s_jacc) begin
                if (b.macc !== a.macc+a.jsum) $fatal(1,"partial sum at %0d",cycles);
                squares=squares+1;
            end
            if (a.s_fin && a.jsum !== b.macc) $fatal(1,"sum at %0d",cycles);
`endif
            if (!reset && {asr,amr} !== {sample,miss}) $fatal(1,"input at %0d",cycles);
            if (a.s_out) begin
                if (av !== ready || ad !== expected)
                    $fatal(1,"reference event %0d got %h expected %h",events,ad,expected);
                if (!ready) stalls=stalls+1;
                if (av && a.refresh) refreshes=refreshes+1;
            end else if (av) $fatal(1,"early output at %0d",cycles);
            #1 clk=1; #1 clk=0; cycles=cycles+1;
        end
    endtask
    initial begin
        if (!$value$plusargs("stall=%d",mode)) $fatal(1,"missing stall mode");
        f=$fopen("events.txt","r");
        if (!f) $fatal(1,"missing vectors");
        tick(); reset=0;
        n=$fscanf(f,"%d %h %h",kind,stimulus,expected);
        while (n==3) begin
            sample=kind; miss=!kind; data=stimulus; loss=stimulus[18:0];
            start_cycle=cycles;
            tick();
            sample=0; miss=0;
            while (!a.s_out) begin
                tick();
                if (cycles-start_cycle > 640) $fatal(1,"event timeout");
            end
            elapsed=cycles-start_cycle;
            if (elapsed>longest) longest=elapsed;
            ready=0;
            if (mode) repeat (1+events%23) tick();
            ready=1;
            tick();
            events=events+1;
            n=$fscanf(f,"%d %h %h",kind,stimulus,expected);
        end
        if (!$feof(f) || events!=1100 || !squares || !refreshes || (mode && !stalls))
            $fatal(1,"missing coverage");
        $display("PASS stalls=%0d events=%0d cycles=%0d paused=%0d longest=%0d squares=%0d refreshes=%0d",
                 mode,events,cycles,stalls,longest,squares,refreshes);
        $finish;
    end
endmodule
