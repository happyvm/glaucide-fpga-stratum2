// SPDX-License-Identifier: Apache-2.0
// The RAM and its committed pointer are abstract. Every TX start
// must have a committed entry. No assumption on the age of that entry.
// Only non-emptiness matters. At a retirement, either a second
// entry is present or the head was alone. Both choices are free.
(* anyseq *) reg has_tail;
reg present = 0;
always @(posedge clk) present <= commit || (present && (!retire || has_tail));
always @* assume(!rst && !rst_tx);
always @(posedge clk_tx) begin
    if (start) assume(present);
end

// Match the queue monitor. A retirement on the observation edge
// itself consumes the head just read and is deliberately allowed.
reg readable = 0;
reg [6:0] read_index = 0;
reg prior_empty = 0, prior_replace = 0;
reg first_observed = 0, replaced = 0;
always @(posedge clk) begin
    readable <= present && !retire;
    read_index <= cookie_rd;
    if (sfd_e) begin
        assert(readable);
        assert(cookie_rd == read_index);
        assert(present);
        assert(!launched);
    end
    if (retire) assert(present);
    assert(!(ok_e && bad_e));
    prior_empty <= !present && commit;
    prior_replace <= present && !has_tail && commit && retire;
    if (prior_empty) first_observed <= 1;
    if (prior_replace) replaced <= 1;
    if (retire) begin
        first_observed <= 0;
        replaced <= 0;
    end
    cover(first_observed && sfd_e && !retire);
    cover(sfd_e && bad_e);
    cover(replaced && sfd_e);
    cover(sfd_e && commit);
end
endmodule
