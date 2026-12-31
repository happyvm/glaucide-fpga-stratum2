// SPDX-License-Identifier: Apache-2.0
// Start at WAIT. Inject the registered results of each cache lookup.
// Read the actual server response words, without a PHY or upstream network.
module repeated;
    reg clk = 0, reset = 0;
    wire [37:0] beat;
    wire valid, header;
    reg [63:0] now;
    arty_top_core_server dut(
        .clk_net(clk),.rst_net(reset),.rst(reset),
        .meta4_valid(1'b0),.meta6_valid(1'b0),.req4_valid(1'b0),.req6_valid(1'b0),
        .time_rw({now,32'd0}),.synced(1'b1),.stratum(8'd2),.rate_limit(16'd8),
        .kod_enable(1'b1),.leak(16'd4096),.tx_latency(64'd4000),
        .stamp_tag(12'd0),.tx_stamp(128'd0),.reply_meta_ready(1'b1),
        .reply_ready(1'b1),.reply_valid(valid),.reply_data(beat),.reply_meta_valid(header)
    );
    task tick;
        begin #2; clk=1; #2; clk=0; #2; end
    endtask
    task probe(input bit v6, old, wrap, input integer scenario);
        reg [63:0] prior, rx, stamp, cookie, origin, tx, received;
        reg hit, monotone;
        integer i;
        begin
            reset=1; tick(); reset=0;
            prior=wrap ? 64'hffffffffffffff00 : 64'h1234567800001000;
            // 0 forward, 1 repeated lookup date, 2 repeated floor but
            // older lookup, 3 backwards, 4 captured TX equal to new T2.
            rx=prior+(scenario==3 ? -64'd1 : scenario==0 || scenario==4 ? 64'd512 : 0);
            cookie=scenario==2 ? prior-4096 : prior;
            stamp=scenario==4 ? rx : cookie+64;
            now=rx+1000;
            dut.st=4; dut.hash_ready=1; dut.bucket_ready=1; dut.rlq=0;
            dut.valid=1; dut.sel6=v6; dut.m_sport=42000; dut.vn=4;
            dut.signed_rw=0; dut.m_rxts=rx; dut.org=64'd111;
            dut.xl_init=2048; dut.xl_clock_ok=1; dut.xl_rows_ready=1;
            dut.xl_floor=prior; dut.xl_have_floor=1;
            dut.xl_client_rx=64'd222; dut.xl_lookup=cookie;
            dut.xl_main_match=!old; dut.xl_old_match=old;
            dut.xl_ctx_q={!old,v6,cookie}; dut.xl_old_ctx_q={old,v6,cookie};
            dut.xl_stamps_q={cookie,stamp}; dut.xl_old_tx_q=stamp;
            hit=scenario==0; monotone=hit || scenario==4;
            #1;
            if ({dut.done,dut.go_n,dut.matching,dut.xl_reply,dut.monotonic} !==
                {3'b111,hit,monotone}) $fatal(1,"decision %d",scenario);
            tick();
            if (header!==1 || dut.xl_barred!==!monotone ||
                (!monotone && dut.xl_barrier!==prior)) $fatal(1,"barrier");
            tick();
            for(i=0;i<12;i=i+1) begin
                if (valid!==1 || beat[5:0]!=={4'hf,i==11,1'b0}) $fatal(1,"word %d",i);
                if (i==6 || i==7) origin={origin[31:0],beat[37:6]};
                if (i==8 || i==9) received={received[31:0],beat[37:6]};
                if (i==10 || i==11) tx={tx[31:0],beat[37:6]};
                if (i==11 && dut.save_ctx!==monotone) $fatal(1,"cache");
                tick();
            end
            if (origin!==(hit ? 64'd222 : 64'd111) || received!==rx ||
                tx!==(hit ? stamp : now+4000) || tx===received ||
                dut.xl_floor!==(monotone ? rx : prior)) $fatal(1,"timestamps %d",scenario);
            $display("%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",v6,old,wrap,scenario,
                     hit,dut.xl_barred,received==prior,monotone);
        end
    endtask
    integer profile, scenario;
    initial begin
        $display("ipv6,old,era,case,xleave,barrier,repeated_t2,saved");
        for (profile=0;profile<8;profile=profile+1)
            for (scenario=0;scenario<5;scenario=scenario+1)
                probe(profile[0],profile[1],profile[2],scenario);
    end
endmodule
