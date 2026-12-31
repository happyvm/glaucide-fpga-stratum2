// SPDX-License-Identifier: Apache-2.0
// Observe each route into S_MISS on the generated IPv4 client.
// Advance synthetic NTP time only at the tested scheduler boundaries.
`timescale 1ns/1ps
module producer;
    localparam [127:0] ADDRESS = 128'hc0000263;
    localparam [63:0] SECOND = 64'h1_00000000;
    reg clk=0, rst=1, ack=0, mv=0, dv=0, grant=0, polling=0, found=1;
    always #10 clk = !clk;
    integer peer, kind, hold_cycles, i;
    reg [63:0] now=0, token=0;
    reg [15:0] generation=0, source_port;
    reg [37:0] beat;
    reg [432:0] meta;
    wire [127:0] req;
    wire [37:0] pay;
    wire req_valid, pay_valid, miss_valid, meta_ready, beat_ready, sample_valid;
    arty_top_core_client dut (
        .clk_net(clk),.rst_net(rst),.rst(rst),
        .up0_addr(ADDRESS),.up0_en(peer==0),.up0_v6(1'b0),
        .up1_addr(ADDRESS),.up1_en(peer==1),.up1_v6(1'b0),
        .up2_addr(ADDRESS),.up2_en(peer==2),.up2_v6(1'b0),
        .up3_addr(ADDRESS),.up3_en(peer==3),.up3_v6(1'b0),
        .local_ip4(32'hc0000201),.netmask(32'hffffff00),.gateway(32'd0),
        .gateway6(128'd0),.local_ll(128'd0),.local_gua(128'd0),.gua_valid(1'b0),.local_mac(48'd2),
        .poll_log2(8'd4),.precision(8'he8),.tx_latency4(64'd0),.tx_latency6(64'd0),
        .time_rw({now,16'd0,generation}),.rnd(64'h1381eadbeef78321),
        .tx_stamp({token,now}),.stamp_present(ack),
        .arp_lookup_ready(1'b1),.arp_resolve_ready(1'b1),.nd_lookup_ready(1'b1),.nd_resolve_ready(1'b1),
        .arp_rsp_valid(1'b1),.arp_rsp_data({found,48'd1}),.nd_rsp_valid(1'b0),.nd_rsp_data(49'd0),
        .req4_ready(polling),.req4_data(req),.req4_valid(req_valid),
        .pay4_ready(polling),.pay4_data(pay),.pay4_valid(pay_valid),
        .req6_ready(1'b0),.pay6_ready(1'b0),
        .meta_data(meta),.meta_valid(mv),.meta_ready(meta_ready),
        .rep_data(beat),.rep_valid(dv),.rep_ready(beat_ready),
        .samples_ready(1'b1),.samples_valid(sample_valid),
        .miss_ready(grant),.miss_valid(miss_valid),.miss_data()
    );
    // Zero-extend older fixtures without truncating the new high bit.
    wire [18:0] loss = dut.miss_data;

    integer attempts=0, timeouts=0, replies=0, dead=0, kods=0, sent=0, failed=0, grants=0;
    always @(posedge clk) if (!rst) begin
        if (sample_valid !== 0) $fatal(1,"unexpected sample");
        if (miss_valid !== (dut.is_miss && grant)) $fatal(1,"loss handshake");
        if (miss_valid) begin
            // Kind 5 withdraws on DENY, then the disabled lookup is an ordinary miss.
            if ($bits(dut.miss_data)==19 && loss[18] !== (kind>=3 && kind<=5 && grants==0))
                $fatal(1,"wrong withdrawal flag");
            grants=grants+1;
        end
        if (dut.w_sent) sent=sent+1;
        if (dut.w_dl) timeouts=timeouts+1;
        if (dut.w_auth && dut.unusable) replies=replies+1;
        if (dut.w_dead) dead=dead+1;
        if (dut.fail) attempts=attempts+1;
        if (dut.fail && dut.give_up && dut.f_sent) failed=failed+1;
        if (dut.w_kod) kods=kods+1;
    end

    task request;
        begin
            polling=1;
            do @(posedge clk); while (!req_valid);
            if (req[47:32] < 16'hc000 || req[31:0] !== {16'd123,16'd48})
                $fatal(1,"request metadata");
            source_port=req[47:32];
            for (i=0;i<12;i=i+1) begin
                @(posedge clk);
                if (pay_valid !== 1 || pay[5:0] !== {4'hf,i==11,1'b0})
                    $fatal(1,"request payload");
                token={token[31:0],pay[37:6]};
            end
            @(negedge clk); polling=0; ack=1;
            @(negedge clk); ack=0;
            repeat (8) @(negedge clk);
        end
    endtask
    task unusable(input [7:0] stratum, input [31:0] refid);
        reg [31:0] word;
        begin
            meta={1'b0,ADDRESS,128'd0,16'd123,source_port,16'd48,48'd1,now,generation};
            mv=1;
            do @(posedge clk); while (!meta_ready);
            @(negedge clk); mv=0;
            for (i=0;i<12;i=i+1) begin
                case(i)
                    0: word={8'h24,stratum,8'd4,8'he8};
                    3: word=refid;
                    6: word=token[63:32];
                    7: word=token[31:0];
                    default: word=0;
                endcase
                beat={word,4'hf,i==11,1'b0};
                dv=1;
                do @(posedge clk); while (!beat_ready);
                @(negedge clk); dv=0;
            end
        end
    endtask
    // Record a first DENY or timeout, rebase, then exercise the two
    // no-packet paths where the last request carries the wrong epoch.
    task rebase;
        begin
            while (!dut.is_miss) @(negedge clk);
            grant=1;
            @(negedge clk); grant=0;
            generation=generation+2;
            repeat (64) @(negedge clk);
            now=now+64*SECOND;
            if (kind==6) begin
                found=0;
                for(i=0;i<8;i=i+1) begin
                    do @(posedge clk); while (!dut.fail);
                    @(negedge clk); now=now+(SECOND>>5);
                end
            end
        end
    endtask

    reg [15:0] tag;
    initial begin
`ifdef BASELINE
        if ($bits(dut.miss_data)!=2) $fatal(1,"expected untagged loss");
`else
        if ($bits(dut.miss_data)!=18 && $bits(dut.miss_data)!=19) $fatal(1,"expected tagged loss");
`endif
        if (!$value$plusargs("peer=%d",peer) || !$value$plusargs("kind=%d",kind) ||
            !$value$plusargs("hold=%d",hold_cycles)) $fatal(1,"parameters");
        now=64'hf1234567_00000000;
        generation=16'h4100;
        repeat (8) @(negedge clk);
        rst=0;
        repeat (64) @(negedge clk);
        now=now+SECOND;
        request();
        case(kind)
            0,6: now=now+2*SECOND;
            1: unusable(16,0);
            2: unusable(0,"RATE");
            3,5: unusable(0,"DENY");
            4: unusable(0,"RSTR");
            default: $fatal(1,"kind");
        endcase
        if(kind>=5) rebase();
        while (!dut.is_miss) @(negedge clk);
        tag=generation;
        if ((kind>=5) !== (dut.request_epoch[peer] != tag)) $fatal(1,"request tag");
        for (i=0;i<hold_cycles;i=i+1) begin
            if (i==0 || i==3) generation=generation+1;
            @(negedge clk);
            if (dut.is_miss !== 1) $fatal(1,"loss discarded");
        end
        grant=1;
        @(posedge clk);
        if (miss_valid !== 1 || loss[1:0] !== peer[1:0]) $fatal(1,"wrong peer");
`ifndef BASELINE
        if (loss[17:2] !== tag) $fatal(1,"tag changed %h != %h",loss[17:2],tag);
`endif
        @(negedge clk); grant=0;
        repeat (32) @(negedge clk);
        if (sent!=1 || attempts!=(kind==6 ? 8:0) || dead!=(kind==5) || failed!=(kind==6) ||
            timeouts!=(kind==0 || kind==6) || replies!=(kind!=0 && kind!=6) ||
            kods!=(kind>=2 && kind<=5) || grants!=1+(kind>=5)) $fatal(1,"path counts");
        if (kind==2 && (peer==0 ? dut.kx0 : peer==1 ? dut.kx1 :
                        peer==2 ? dut.kx2 : dut.kx3) !== 4'd5) $fatal(1,"RATE");
        if (kind>=3 && kind<=5 && (peer==0 ? dut.dd0 : peer==1 ? dut.dd1 :
                        peer==2 ? dut.dd2 : dut.dd3) !== 1'b1) $fatal(1,"DENY/RSTR");
        $display("PASS %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
                 kind,peer,hold_cycles,tag,generation,grants,timeouts,replies,kods,dead,failed,attempts);
        $finish;
    end
    initial begin #200000; $fatal(1,"timeout st=%d attempts=%d",dut.st,attempts); end
endmodule
