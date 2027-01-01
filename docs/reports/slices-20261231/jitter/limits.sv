// SPDX-License-Identifier: Apache-2.0
// Exercise all four slots independently. The single-peer case makes a lost
// overflow flag observable on the interface even for an otherwise valid peer.
module limits;
    reg clk=0, rst=1, send=0, ready=1;
    reg [452:0] stats=0;
    reg [2:0] sources=1;
    localparam [63:0] NOW=64'he875470200000000;
    localparam [127:0] IDS=128'hcb007107c6336404b70a6091c0000263;
    wire accept_a,accept_b,valid_a,valid_b;
    wire [508:0] data_a,data_b;
    gold a(rst,clk,rst,stats,send,accept_a,NOW,sources,IDS,data_a,valid_a,ready);
    trial b(rst,clk,rst,stats,send,accept_b,NOW,sources,IDS,data_b,valid_b,ready);
    integer cycles=0, events=0, eligible=0, rejected=0;
    reg emitted,taken;
    task automatic tick;
        begin
            #1;
            if ({accept_a,valid_a,data_a} !== {accept_b,valid_b,data_b} ||
                ^{accept_a,valid_a,data_a} === 1'bx)
                $fatal(1,"interface mismatch cycle %0d jitter %h",cycles,stats[241:178]);
            emitted=valid_a;
            taken=accept_a;
            if (emitted) begin
                if (data_a[492]) eligible=eligible+1;
                else rejected=rejected+1;
            end
            clk=1; #1; clk=0;
            cycles=cycles+1;
        end
    endtask
    task automatic sample(input [1:0] peer,input [63:0] jitter);
        integer elapsed;
        begin
            rst=1; tick(); rst=0;
            sources=peer==0 ? 1 : 4;
            stats={16'd0,peer,1'b1,64'd0,64'd0,64'd0,jitter,8'hff,8'd1,2'd0,32'd0,32'd0,32'd0,NOW};
            send=1; tick();
            if (!taken) $fatal(1,"input refused");
            send=0; ready=0;
            repeat(8) tick();
            ready=1; elapsed=0;
            while(!emitted && elapsed<550) begin tick(); elapsed=elapsed+1; end
            if (!emitted) $fatal(1,"timeout");
            events=events+1;
        end
    endtask
    integer p,i;
    initial begin
        for (p=0;p<4;p=p+1) begin
            sample(p,0);
            sample(p,257);
            sample(p,64'hffffffffffffffff);
            for (i=32;i<64;i=i+1) begin
                sample(p,(64'd1<<i)-1);
                sample(p,(64'd1<<i));
                sample(p,(64'd1<<i)+1);
            end
        end
        if (!eligible || !rejected || events!=396) $fatal(1,"coverage");
        $display("PASS events=%0d cycles=%0d eligible=%0d rejected=%0d",events,cycles,eligible,rejected);
    end
endmodule
