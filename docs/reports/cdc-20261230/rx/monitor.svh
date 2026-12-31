// SPDX-License-Identifier: Apache-2.0
// Free phases and clocks, no reset inside a service interval.
always @* assume (!rst && !rst_rx);
// Ghost copies track the original binary pointers through two stages.
// These values are used only for the proof, never to drive the FIFO.
reg [11:0] rq1 = 0, rq2 = 0, wq1 = 0, wq2 = 0;
always @(posedge clk_rx) begin
    rq1 <= rbin;
    rq2 <= rq1;
end
always @(posedge clk) begin
    wq1 <= wbin;
    wq2 <= wq1;
end
always @($global_clock) begin
    assert (rgray_w1 == (rq1 ^ (rq1 >> 1)));
    assert (rgray_w2 == (rq2 ^ (rq2 >> 1)));
    assert (wgray_r1 == (wq1 ^ (wq1 >> 1)));
    assert (wgray_r2 == (wq2 ^ (wq2 >> 1)));
end

// All differences are modulo 4096. "used" counts words not yet fetched.
// A fetched word can be waiting in the destination register as well.
wire [11:0] used = wbin - rbin;
wire [11:0] rd_new = wq1 - rbin;
wire [11:0] rd_seen = wq2 - rbin;
wire [11:0] wr_new = wbin - rq1;
wire [11:0] wr_seen = wbin - rq2;
always @($global_clock) begin
    assert (wgray == (wbin ^ (wbin >> 1)));
    assert (rgray == (rbin ^ (rbin >> 1)));
    assert (rd_seen <= rd_new && rd_new <= used);
    assert (used <= wr_new && wr_new <= wr_seen);
    assert (wr_seen <= 12'd2048);
    assert (full == (wr_seen == 12'd2048));
    assert (push == (inp_valid && inp_ready));
    assert (push == (inp_valid && wr_seen < 12'd2048));
    if (push && fetch) assert (wbin[10:0] != rbin[10:0]);
    assert (fetch == ((!valid || out_ready) && rd_seen != 0));
    if (push) assert (used < 12'd2048);
    if (fetch) assert (used > 0);
    cover (rd_new > rd_seen && wr_seen > used);
    cover (valid && !out_ready && used > 0);
end

// Check the result of the most recent local edge at every global step.
// This includes stops longer than the induction depth.
reg [11:0] next_write = 0, next_read = 0, prev_wgray = 0, prev_rgray = 0;
reg wrote = 0, fetched = 0, blocked = 0;
always @(posedge clk_rx) begin
    next_write <= wbin + {11'd0, push};
    prev_wgray <= wgray;
    wrote <= push;
end
always @(posedge clk) begin
    next_read <= rbin + {11'd0, fetch};
    prev_rgray <= rgray;
    fetched <= fetch;
    blocked <= valid && !out_ready;
end
always @($global_clock) begin
    assert (wbin == next_write);
    assert (wrote ? $onehot(wgray ^ prev_wgray) : wgray == prev_wgray);
    assert (rbin == next_read);
    assert (fetched ? $onehot(rgray ^ prev_rgray) : rgray == prev_rgray);
    assert (valid == (fetched || blocked));
end
// Before the first write to an arbitrary address, neither pointer can
// have wrapped. An empty slot may not feed the output register.
(* anyconst *) reg [10:0] watched;
reg written = 0;
always @(posedge clk_rx) if (inp_valid && inp_ready && wbin[10:0] == watched) written <= 1;
always @($global_clock) begin
    if (!written) assert (wbin <= {1'b0, watched} && rbin <= wbin);
    if (fetch && rbin[10:0] == watched) assert (written);
end
endmodule
