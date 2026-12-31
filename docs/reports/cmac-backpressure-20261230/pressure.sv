// SPDX-License-Identifier: Apache-2.0
// Two required CMAC peers and an optional plain control.
module pressure #(parameter integer MISS_WIDTH=18);
    localparam [63:0] T1 = 64'hec00000000000000;
    localparam [127:0] PEER4 = 128'hc0000263, PEER6 = 128'h20010db8000000000000000000000099;
    localparam [127:0] CONTROL = 128'hc0000264;
    reg clk=0, rst=1, mv=0, dv=0, stamp=0, qr=0, pr=0, sr=0, mr=0;
    always #10 clk = ~clk;
    integer file, hold, scenario, attempt, count, event_no;
    integer clks, polls, replies, samples, misses, verify, signing, queued;
    integer blocked_q, blocked_p, blocked_s, blocked_m, stall;
    integer full_verify, full_sample, words_in, words_out, full_sign, queued_tx;
    integer active_slot, active_id, active_ok, active_samples;
    reg [63:0] now, active_t4;
    reg [543:0] request;
    reg [37:0] beat;
    reg [432:0] meta;
    wire [379:0] sample;
    wire [MISS_WIDTH-1:0] miss;
    wire [127:0] req4;
    wire [351:0] req6;
    wire [37:0] p4, p6;
    wire q4v, q6v, p4v, p6v, sample_valid, miss_valid, mready, dready;
    wire [37:0] data = p6v ? p6 : p4;
    // Same generated two-entry payload channel as cp_chan in arty_top.
    // The producer offers the first word alongside the pending metadata.
    wire [37:0] payload;
    wire payload_valid, payload_ready;
    arty_top_txhdl_chan #(.W(38)) cp_chan (
        .clk(clk), .rst(rst),
        .tx_data(beat), .tx_valid(dv && dready), .tx_ready(dready),
        .rx_data(payload), .rx_valid(payload_valid), .rx_ready(payload_ready)
    );
    arty_top_core_client dut (
        .clk_net(clk), .rst_net(rst), .rst(rst),
        .up0_addr(PEER4), .up0_en(scenario!=2), .up0_v6(1'b0),
        .up1_addr(PEER6), .up1_en(scenario!=1), .up1_v6(1'b1),
        .up2_addr(CONTROL), .up2_en(scenario==0), .up2_v6(1'b0),
        .up3_addr(128'd0), .up3_en(1'b0), .up3_v6(1'b0),
        .local_ip4(32'hc0000201), .netmask(32'hffffff00), .gateway(32'd0),
        .local_ll(128'hfe800000000000000000000000000001), .gateway6(128'd0),
        .local_gua(128'h20010db8000000000000000000000001), .gua_valid(1'b1), .local_mac(48'd2),
        .poll_log2(8'd4), .precision(8'he8), .tx_latency4(64'd0), .tx_latency6(64'd0),
        .time_rw({now, 32'd0}), .rnd(64'h13579bdf8246aace),
        .tx_stamp({request[223:160], now}), .stamp_present(stamp),
        .arp_lookup_ready(1'b1), .arp_resolve_ready(1'b1), .nd_lookup_ready(1'b1), .nd_resolve_ready(1'b1),
        .arp_rsp_valid(1'b1), .arp_rsp_data({1'b1, 48'd1}), .nd_rsp_valid(1'b1), .nd_rsp_data({1'b1, 48'd1}),
        .req4_ready(qr), .req4_data(req4), .req4_valid(q4v),
        .req6_ready(qr), .req6_data(req6), .req6_valid(q6v),
        .pay4_ready(pr), .pay4_data(p4), .pay4_valid(p4v),
        .pay6_ready(pr), .pay6_data(p6), .pay6_valid(p6v),
        .meta_data(meta), .meta_valid(mv), .meta_ready(mready),
        .rep_data(payload), .rep_valid(payload_valid), .rep_ready(payload_ready),
        .samples_ready(sr), .samples_valid(sample_valid), .samples_data(sample),
        .miss_ready(mr), .miss_valid(miss_valid), .miss_data(miss)
    );

    // Once a result is pending, withhold its grant for exactly hold cycles.
    always @(negedge clk) begin
        sr=0; mr=0;
        if (!rst && (dut.is_smp || dut.is_miss)) begin
            if (stall==hold) begin sr=dut.is_smp; mr=dut.is_miss; end
            else stall=stall+1;
        end else stall=0;
    end

    always @(posedge clk) if (!rst) begin
        clks=clks+1;
        if (dut.is_req && !qr) blocked_q=blocked_q+1;
        if (dut.is_pay && !pr) blocked_p=blocked_p+1;
        if (dut.is_smp && !sr) blocked_s=blocked_s+1;
        if (dut.is_miss && !mr) blocked_m=blocked_m+1;
        if (mv && !mready) queued=queued+1;
        if (dv && dready) words_in=words_in+1;
        if (payload_valid && payload_ready) words_out=words_out+1;
        if (!dready && dut.is_verify) full_verify=full_verify+1;
        if (!dready && dut.is_smp && !sr) full_sample=full_sample+1;
        if (!dready && dut.is_sign) full_sign=full_sign+1;
        if (mv && ((dut.is_req && !qr) || (dut.is_pay && !pr))) queued_tx=queued_tx+1;
        if (dut.is_verify) verify=verify+1;
        if (dut.is_sign) signing=signing+1;
        if (dut.w_kod || (dut.w_auth && !active_ok)) $fatal(1,"unexpected acceptance %0d",active_id);
        if ((q4v || q6v) && !qr || (p4v || p6v) && !pr ||
            (sample_valid && !sr) || (miss_valid && !mr)) $fatal(1,"grant violated");
        if ((dut.is_smp || dut.is_miss) && mready) $fatal(1,"RX overtook an output");
        if (dut.is_smp && !mv) $fatal(1,"missing backlog at sample %0d",active_id);
        if (miss_valid) begin
            if (scenario==0 || attempt==0 || miss!==scenario-1 || misses!=0)
                $fatal(1,"unexpected miss");
            misses=misses+1;
        end
        if (sample_valid) begin
            if (!active_ok || active_samples!=0 || sample[379:364]!==0 ||
                sample[363:362]!==active_slot[1:0] || sample[361:298]!==0 ||
                sample[297:234]!==64'h20000 || sample[169:106]!==active_t4 ||
                sample[95:64]!==active_id[31:0]) $fatal(1,"sample mismatch %0d",active_id);
            active_samples=active_samples+1;
            samples=samples+1;
        end
    end

    // Metadata, nonce low word and final word are independent stall sites.
    task poll(input integer slot);
        integer i, words;
        begin
            words = slot==2 ? 12 : 17;
            wait(dut.is_req);
            @(negedge clk);
            repeat (hold) @(negedge clk);
            qr=1;
            @(posedge clk);
            if (q6v !== (slot==1) || q4v !== (slot!=1)) $fatal(1,"poll family %0d",slot);
            if (slot==1 ? (req6[303:176]!==PEER6 || req6[47:0]!=={16'd123,16'd123,16'd68}) :
                (req4[79:48] !== (slot==0 ? PEER4[31:0] : CONTROL[31:0]) ||
                 req4[47:0] !== {16'd123,16'd123,slot==0 ? 16'd68 : 16'd48}))
                $fatal(1,"poll metadata %0d",slot);
            @(negedge clk); qr=0; request=0;
            for (i=0;i<words;i=i+1) begin
                if (i==11 || (i==words-1 && words==17)) repeat (hold) @(negedge clk);
                pr=1;
                do @(posedge clk); while (!(p4v || p6v));
                if (p6v !== (slot==1) || p4v !== (slot!=1) ||
                    data[5:0] !== {4'hf,i==words-1,1'b0}) $fatal(1,"poll payload");
                request[543-32*i-:32]=data[37:6];
                @(negedge clk); pr=0;
            end
            $display("POLL %0d %0d %0d %h",scenario,attempt,slot,request);
            polls=polls+1;
            stamp=1; @(negedge clk); stamp=0;
        end
    endtask

    // Offer the next frame immediately after the previous last word, and
    // keep the same metadata at the head until it is actually consumed.
    task packet;
        integer slot, length, ok, id, i;
        reg [63:0] t4;
        reg [31:0] value;
        begin
            if ($fscanf(file,"%d%d%d%d%h",slot,length,ok,id,t4)!=5) $fatal(1,"missing frame");
            meta={slot==1, slot==0 ? PEER4 : slot==1 ? PEER6 : CONTROL,
                  128'd0,16'd123,16'd123,length[15:0],48'd1,t4,16'd0};
            fork
                begin
                    mv=1;
                    do @(posedge clk); while (!mready);
                    @(negedge clk); mv=0;
                    if (active_samples!=active_ok) $fatal(1,"missing sample %0d",active_id);
                    active_id=id; active_t4=t4; active_slot=slot; active_ok=ok; active_samples=0;
                end
                begin
                    for (i=0;i<length/4;i=i+1) begin
                        if ($fscanf(file,"%h",value)!=1) $fatal(1,"missing word");
                        beat={value,4'hf,i==length/4-1,1'b0}; dv=1;
                        do @(posedge clk); while (!dready);
                        @(negedge clk); dv=0;
                    end
                end
            join
            replies=replies+1;
        end
    endtask

    initial begin
        if (!$value$plusargs("hold=%d",hold)) $fatal(1,"no hold");
        file=$fopen("stream.hex","r");
        for (scenario=0;scenario<3;scenario=scenario+1) begin
            rst=1; now=T1; active_ok=0; active_samples=0;
            clks=0; polls=0; replies=0; samples=0; misses=0; verify=0; signing=0; queued=0;
            blocked_q=0; blocked_p=0; blocked_s=0; blocked_m=0;
            full_verify=0; full_sample=0; words_in=0; words_out=0; full_sign=0; queued_tx=0;
            repeat (4) @(negedge clk);
            rst=0;
            if (scenario==2) repeat (120) @(negedge clk);
            for (attempt=0;attempt<2;attempt=attempt+1) begin
                now=T1+(attempt*64'h200000000);
                if (scenario==0) begin
                    poll(0);
                    repeat (120) @(negedge clk);
                    now=now+64'h40000000;
                    // Pending clear response for slot 0 during the entire
                    // blocked grant and signed payload of the slot 1 poll.
                    fork
                        poll(1);
                        begin
                            wait(dut.is_req); @(negedge clk);
                            packet();
                        end
                    join
                    repeat (120) @(negedge clk);
                    now=now+64'h40000000; poll(2);
                end else begin
                    if (scenario==2) now=now+64'h40000000;
                    if (attempt==0) poll(scenario-1);
                    else fork
                        poll(scenario-1);
                        begin
                            wait(dut.is_miss); @(negedge clk);
                            packet();
                        end
                    join
                end
                if ($fscanf(file,"%d",count)!=1) $fatal(1,"missing count");
                for (event_no=0;event_no<count;event_no=event_no+1) packet();
                repeat (80) @(negedge clk);
                if (active_samples!=active_ok || !dut.is_scan || words_in!=words_out || payload_valid)
                    $fatal(1,"stream did not drain");
            end
            $display("RESULT %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
                     scenario,clks,polls,replies,samples,misses,verify,signing,
                     queued,blocked_q,blocked_p,blocked_s,blocked_m,full_verify,full_sample,words_out,
                     full_sign,queued_tx);
        end
        $finish;
    end
    initial begin
        repeat (1000000) @(posedge clk);
        $fatal(1,"timeout scenario %0d round %0d state %0d",scenario,attempt,dut.st);
    end
endmodule
