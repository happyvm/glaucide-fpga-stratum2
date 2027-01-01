// SPDX-License-Identifier: Apache-2.0
// One ticket per frame. A start reserves a ticket until its result reaches SYS.
// An early underrun can retire it before the tail has drained (busy stays set).
wire [8:0] stages = {t_ok^ok1, ok1^ok2, ok2^ok3, t_bad^bd1, bd1^bd2,
                     bd2^bd3, pend, ack^ak1, ak1^ak2};
wire reserved = unres || ok_fl || bad_fl;
reg [10:0] issued = 0, published = 0;
wire [10:0] first_ticket = issued - busy;
wire [10:0] span = published - first_ticket;
reg [10:0] ticket [0:1023];
always @(posedge clk) begin
    if (rst) begin
        issued <= 0;
        published <= 0;
    end
    else begin
        if (f_r && start) issued <= issued + 1;
        if (f_w && commit) published <= published + 1;
        if (f_w && wr) ticket[wptr[9:0]] <= published;
    end
end

// Every live word carries the number of its commit, including the open
// suffix (next commit). Consecutive labels change exactly at last.
function automatic ordered;
    input [9:0] index;
    reg [10:0] pos, after_word;
    reg [10:0] label, successor, rank, length;
    reg last;
    begin
        pos = {rptr[10] ^ (index < rptr[9:0]), index};
        after_word = pos + 1;
        last = mem[index][0];
        label = ticket[index];
        successor = label + last;
        rank = published - label;
        length = cptr - pos;
        ordered = 1;
        if (pos != wptr && within_arc(rptr, pos, wptr)) begin
            ordered = (pos != rptr || label == first_ticket)
                && (within_arc(cptr, pos, wptr) ? (!last && label == published) :
                    (rank != 0 && rank <= length))
                && (after_word == wptr ? successor == published :
                    successor == ticket[after_word[9:0]])
                && ((after_word != cpt && after_word != cx && after_word != cptr) || last);
        end
    end
endfunction

(* anyconst *) reg [9:0] index;
reg prior_heads = 1;
reg readable = 0;
always @(posedge clk) begin
    // Universal induction. The guard only uses *earlier* concrete heads and
    // is independent of index. Its first violation is checked at that index.
    prior_heads <= prior_heads && ordered(rptr[9:0]) && ordered(rp1[9:0]);
    if (f_w) readable <= !rst && !retire && depth != 0;
    if (prior_heads) begin
        assert (ordered(index));
        assert ((stages & (stages-1'b1)) == 0);
        assert ((stages != 0) == (par_w != ak2));
        assert (!unres || stages == 0);
        assert (!busy || (have && !sent_last));
        assert (!have || readq[0] == mem[rptr[9:0]][0]);
        assert (published[6:0] == cookie_wr);
        assert (issued[6:0] == cookie_rd + {6'b0,reserved});
        assert (span == {4'b0,depth} + busy - reserved);
        assert (depth <= 64 && depth >= reserved);
        assert ((span == 0) == (rptr == cptr));
        assert (span <= 65);
        assert (!start || (!reserved && depth != 0));
        if (start && index == rptr[9:0]) assert (ticket[index] == issued && ticket[index][6:0] == cookie_rd);
        assert (!readable || depth != 0);
        assert (readable || (ok1 == ok3 && bd1 == bd3));
        assert (!(ok_e && bad_e));
        assert (!retire || (readable && !pend && depth != 0));
        assert (!retire || (reserved && cookie_rd == issued[6:0] - 7'd1));
        assert (!ok_e || ok_fl);
        assert (!bad_e || bad_fl);
    end
end
endmodule
