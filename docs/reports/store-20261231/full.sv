// SPDX-License-Identifier: Apache-2.0
// Stand-alone store test. SFD and stamp consumption are driven by this bench.
`timescale 1ns/1ps
module full_store;
    reg clk = 0, tx = 0, run = 1, rst = 1, enable_sfd = 0;
    reg [37:0] din = 0;
    reg valid = 0;
    wire ready, send, event_out;
    wire [37:0] dout;
    integer phase, sent = 0, seen = 0, queued = 0, stamps = 0, finishes = 0;
    integer blocked = 0, held = 0, tx_steps = 0, waits = 0, rewinds = 0;
    reg [37:0] expected [0:8191];
    reg [95:0] now = 0;
    reg [7:0] t = 0;
    always #5 clk = !clk;
    initial begin
        if (!$value$plusargs("phase=%d",phase)) $fatal(1,"phase");
        #(phase);
        forever begin
            #20;
            if (run) tx = !tx;
        end
    end
    wire downstream = tx_steps % 11 != 3 && tx_steps % 19 != 7;
    wire stamp_ready = t[3:0] >= 5;
    wire sfd = enable_sfd && dut.unres && !dut.sfd_seen;
    arty_top_core_tx_path_store dut(.clk(clk),.rst(rst),.clk_tx(tx),.rst_tx(rst),
        .frames_data(din),.frames_valid(valid),.frames_ready(ready),.time_rw(now),
        .sfd(sfd),.underrun(1'b0),.stamps_valid(event_out),.stamps_ready(stamp_ready),
        .tx_frames_data(dout),.tx_frames_valid(send),.tx_frames_ready(downstream));

    always @(posedge clk) if (!rst) begin
        now <= now+96'd184467440737;
        t <= t+1;
        if (event_out === 1'b1) stamps <= stamps+1;
        if (valid && !ready) begin
            if (dut.full) blocked <= blocked+1;
            else if (dut.cookie_full && din[1]) held <= held+1;
            else $fatal(1,"unexpected input stall");
        end
        if (ready === 1'b1) begin
            if (!valid) $fatal(1,"spurious acceptance");
            if (din[0]) begin
                queued <= sent;
                rewinds <= rewinds+1;
            end else begin
                expected[queued] <= din;
                queued <= queued+1;
                if (din[1]) sent <= queued+1;
            end
        end
        if (dut.used > 1024 || dut.depth > 64) $fatal(1,"overflow");
    end
    always @(posedge tx) if (!rst) begin
        tx_steps <= tx_steps+1;
        if (!downstream && dut.have) waits <= waits+1;
        if (send === 1'b1) begin
            if (!downstream || seen >= sent || dout !== expected[seen])
                $fatal(1,"unexpected output at %0d, committed %0d",seen,sent);
            seen <= seen+1;
            if (dout[1]) finishes <= finishes+1;
        end
    end
    task automatic word(input integer id, input integer index, input integer n, input bit abort);
        reg [3:0] keep;
        begin
            keep = index != n-1 ? 15 : id%4 == 0 ? 8 : id%4 == 1 ? 12 : id%4 == 2 ? 14 : 15;
            @(negedge clk);
            valid = 1;
            din = {8'hba,id[11:0],index[11:0],keep,index==n-1,abort && index==n-1};
            @(posedge clk);
            while (ready !== 1'b1) @(posedge clk);
        end
    endtask
    task automatic packet(input integer id, input integer n, input bit abort);
        integer i;
        for (i=0;i<n;i=i+1) word(id,i,n,abort);
    endtask
    task automatic idle;
        begin
            @(negedge clk);
            valid = 0;
        end
    endtask
    integer i;
    initial begin
        repeat (8) @(negedge tx);
        run = 0;
        @(negedge clk);
        rst = 0;
        // A 16-word speculative prefix at full occupancy must be removable.
        for (i=0;i<63;i=i+1) packet(i,16,0);
        packet(255,17,1);
        idle();
        if (dut.wptr != 1008 || queued != 1008 || rewinds != 1) $fatal(1,"rollback");
        packet(63,16,0);
        idle();
        if (!dut.full || !dut.cookie_full || sent != 1024) $fatal(1,"not full");
        fork
            begin
                repeat (32) @(negedge clk);
                #0.1 run = 1;
                wait (seen == 16);
                repeat (40) @(negedge clk);
                if (held == 0 || stamps != 0) $fatal(1,"cookie gate");
                #0.1 enable_sfd = 1;
            end
            begin
                packet(64,16,0);
                for (i=65;i<173;i=i+1) begin
                    if (i%9==0) packet(300+i,7+i%13,1);
                    packet(i,16+i%31,0);
                end
                idle();
            end
        join
        wait (seen == sent && stamps == 173);
        repeat (30) @(negedge tx);
        if (sent < 4096 || queued != sent || seen != sent || finishes != 173 ||
            stamps != 173 || blocked < 30 || waits == 0 || rewinds != 13 ||
            dut.used != 0 || dut.depth != 0 || dut.rptr != dut.wptr ||
            dut.cpt != dut.cptr || dut.pend || dut.unres) $fatal(1,"end state");
        $display("%0d,%0d,%0d,%0d,%0d,%0d,%0d,%0d",phase,seen,finishes,stamps,rewinds,blocked,held,waits);
        $finish;
    end
    initial begin
        #2000000;
        $fatal(1,"deadline, sent %0d, seen %0d, stamps %0d",sent,seen,stamps);
    end
endmodule
