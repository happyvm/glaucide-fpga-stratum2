// SPDX-License-Identifier: Apache-2.0
// Within an arc beginning at first and ending at stop, modulo 2048.
function automatic within_arc;
    input [10:0] first, point, stop;
    begin
        within_arc = first <= stop ? first <= point && point <= stop :
                                    first <= point || point <= stop;
    end
endfunction
reg [10:0] f_rg1 = 0, f_rg2 = 0;
always @(posedge clk) if (f_w) begin
    f_rg1 <= rst ? 0 : rptr;
    f_rg2 <= rst ? 0 : f_rg1;
end
wire [4:0] changes = {hreq ^ hq1, hq1 ^ hq2, hq2 ^ hq3, hq3 ^ ha1, ha1 ^ ha2};
always @(posedge clk) begin
    assume (rst == rst_tx);
    if (rst) assume (f_w && f_r);
    assert (rgray == (rptr ^ (rptr >> 1)));
    assert (rg1 == (f_rg1 ^ (f_rg1 >> 1)));
    assert (rg2 == (f_rg2 ^ (f_rg2 >> 1)));
    assert (rs_n == f_rg2);
    assert ((changes & (changes-1'b1)) == 0);
    assert (hq3 != hreq || cpt == cx);
    assert (within_arc(rb, f_rg2, f_rg1));
    assert (within_arc(rb, f_rg1, rptr));
    assert (within_arc(rb, rptr, cpt));
    assert (within_arc(rb, cpt, cx));
    assert (within_arc(rb, cx, cptr));
    assert (within_arc(rb, cptr, wptr));
    assert (within_arc(rb, wptr, {~rb[10],rb[9:0]}));
    assert (full == (wptr == {~rb[10],rb[9:0]}));
    assert (!have || read_valid);
    assert (tx_frames_valid == (have && allow && tx_frames_ready));
    assert (take == frames_ready);
    assert (wr == (frames_ready && !abort_in));
    assert (rewind == (frames_valid && abort_in));
    assert (commit == (wr && frames_data[1]));
    assert (!wr || !full);
    assert (!rewind || (!wr && !commit));
    assert (!snd || rptr != cptr);
    if (f_w && f_r && wr && snd) assert (wptr[9:0] != rptr[9:0]);
end

`ifndef POINTERS
(* anyconst *) reg [9:0] address;
reg [37:0] original;
reg tracked = 0;
wire [10:0] location = {rptr[10] ^ (address < rptr[9:0]),address};
wire [10:0] following = location + 1;
wire live = location != wptr && within_arc(rptr,location,wptr);
wire at_head = address == rptr[9:0];
wire [1:0] lanes = original[5:2] == 8 ? 0 : original[5:2] == 12 ? 1 :
                   original[5:2] == 14 ? 2 : 3;
wire [34:0] packed_word = {original[37:6], lanes, original[1]};
always @(posedge clk) begin
    if (rst) tracked <= 0;
    else if (f_w && wr && wptr[9:0] == address) begin
        tracked <= 1;
        original <= frames_data;
    end
    if (f_w && wr) begin
        assume (frames_data[5:2] == 8 || frames_data[5:2] == 12 ||
                frames_data[5:2] == 14 || frames_data[5:2] == 15);
        assume (frames_data[1] || frames_data[5:2] == 15);
        assume (!frames_data[0]);
    end
    if (tracked) begin
        assert (mem[address] == packed_word);
        assert (!original[0] && (original[5:2] == 8 || original[5:2] == 12 ||
                original[5:2] == 14 || original[5:2] == 15));
        assert (original[1] || original[5:2] == 15);
    end
    if (live) begin
        assert (tracked);
        if (within_arc(cptr,location,wptr)) assert (!original[1]);
        if (following == cptr || following == cx || following == cpt)
            assert (original[1]);
    end
    if (have && at_head) begin
        assert (readq == packed_word);
        if (tx_frames_valid) assert (tx_frames_data == original);
    end
end
`endif
`ifdef WITNESSES
reg saw_abort = 0, saw_wait = 0;
always @(posedge clk) begin
    if (rst) begin
        saw_abort <= 0;
        saw_wait <= 0;
    end else begin
        if (f_w && rewind && wptr != cptr) saw_abort <= 1;
        if (f_r && have && !tx_frames_ready) saw_wait <= 1;
        cover (f_w && f_r && wr && read_at[9:0] == wptr[9:0]);
        cover (saw_abort && saw_wait && f_r && snd && at_head && original[5:2] == 14);
        cover (f_w && f_r && commit && snd && hq_e);
        cover (f_r && snd && at_head && !original[1]);
        cover (f_r && snd && cpt == rp1 && cptr != cpt);
    end
end
`endif
`ifdef PROGRESS
// Track any committed end-pointer, even if later frames are published
// together with it. No hypotheses about either clock advancing.
(* anyseq *) reg choose;
reg inflight = 0, forwarded = 0;
reg [10:0] goal;
wire select_commit = !inflight && f_w && commit && choose;
wire publish = f_r && hq_e && forwarded;
wire [3:0] request = (hreq != hq1) ? 3 : (hreq != hq2) ? 2 : (hreq != hq3) ? 1 : 0;
wire [3:0] feedback = (hreq != ha1) ? 3 : (hreq != ha2) ? 2 : 1;
wire [3:0] remaining = !inflight ? 0 : forwarded ? request :
                       request != 0 ? request + 6 : feedback + 3;
wire service = request != 0 ? f_r : f_w;
reg [3:0] predicted = 0;
reg checking = 0;
reg released = 0;
reg [10:0] delayed = 0;
always @(posedge clk) begin
    if (f_w) delayed <= rst ? 0 : f_rg2;
    assert (rb == delayed);
    assert (!full || rb != rptr || rptr != cptr || wptr == {~cptr[10],cptr[9:0]});
    if (rst) begin
        inflight <= 0;
        forwarded <= 0;
    end else if (select_commit) begin
        inflight <= 1;
        goal <= wptr1;
    end else if (publish) begin
        inflight <= 0;
        forwarded <= 0;
    end else if (inflight && f_w && offer) forwarded <= 1;
    checking <= !rst && inflight;
    predicted <= remaining - service;
    released <= !rst && publish;
    if (checking) assert (remaining == predicted);
    assert (!forwarded || inflight);
    if (inflight) begin
        assert (remaining > 0 && remaining <= 9);
        assert (within_arc(rptr,goal,cptr) && goal != rptr);
        assert (within_arc(cpt,goal,cptr) && goal != cpt);
        if (forwarded) begin
            assert (request > 0);
            assert (within_arc(cpt,goal,cx));
        end else assert (within_arc(cx,goal,cptr) && goal != cx);
    end
    if (released) assert (have && within_arc(rptr,goal,cpt) && goal != rptr);
`ifdef WITNESSES
    cover (inflight && remaining == 9);
    cover (released && goal != cpt);
    cover (inflight && !forwarded && request == 0 && feedback == 3 && !f_w);
    cover (released && tx_frames_valid && f_r);
`endif
end
`endif
