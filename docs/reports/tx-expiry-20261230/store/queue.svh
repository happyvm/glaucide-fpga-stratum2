// SPDX-License-Identifier: Apache-2.0
// Un emplacement physique symbolique suit toutes ses réutilisations.
(* anyconst *) reg [5:0] slot;
reg [75:0] reference = 0;
reg [6:0] pushed = 0, popped = 0, count = 0;
reg readable = 0;
// Indice absolu du premier élément indemne, modulo 128.
reg [6:0] boundary = 0;
reg expired_slot = 0;
reg reply_slot_ref = 0;
reg after_launch = 0, rejected = 0;
wire [5:0] distance = slot - popped[5:0];
wire [6:0] before_boundary = boundary - popped;
wire pop = ok_e || bad_e;
wire push = frames_valid && frames_data[1] && !frames_data[0] && !full && count < 64;
always @* begin
    assume(!rst);
    assume(!(ok_e && bad_e));
    assume(!pop || count != 0);
    assume(!sfd_e || (count != 0 && !after_launch));

    assert(cookie_wr == pushed && cookie_rd == popped);
    assert(count <= 64 && count == pushed - popped);
    assert(cookie_full == (count == 64));
    assert(commit == push);
    assert(!push || count < 64);
    assert(!readable || count != 0);
    assert(stale == before_boundary && before_boundary <= count);
    assert(launched == after_launch && expire == rejected);
    assert(!expire || (reply && before_boundary != 0));
    assert(replies[slot] == reply_slot_ref);
    if (popped[5:0] == slot && count != 0)
        assert(reply == reply_slot_ref);
    assert(reject_w == (before_boundary != 0 && reply && !after_launch));
    if (distance < count)
        assert(expired_slot == (distance < before_boundary));
    assert(cookies[slot] == reference);
    if (readable && popped[5:0] == slot)
        assert(cookie_head == reference);
    if (pop && push)
        assert(popped[5:0] != pushed[5:0]);
end
always @(posedge clk) begin
    if (push) begin
        pushed <= pushed + 1;
        if (pushed[5:0] == slot) begin
            reference <= cookie_data;
            reply_slot_ref <= ntp && !ntp_request;
        end
    end
    if (pop) popped <= popped + 1;
    if (quarantine) begin
        boundary <= pushed + push;
        expired_slot <= 1;
    end else begin
        if (push && pushed[5:0] == slot) expired_slot <= 0;
        if (pop && popped == boundary) boundary <= popped + 1;
    end
    count <= count + push - pop;
    readable <= !pop && count != 0;
    after_launch <= !pop && (after_launch || sfd_e);
    rejected <= !pop && (rejected || (before_boundary != 0 && reply && !after_launch));
end
`ifdef WRAP
// Témoin dirigé de remplissage, retrait et réutilisation de la case 0.
reg [7:0] step = 0;
always @(posedge clk) step <= step + 1;
always @* begin
    assume(slot == 0 && frames_valid && frames_data == 2 && !full);
    assume(quarantine == (step == 63));
    assume(!ok_e && (bad_e == (step == 64)) && !sfd_e);
    assume(cookie_data == step && ntp && !ntp_request);
    cover(cookie_full && stale == 64 && !commit && pop);
    cover(cookie_wr == 65 && cookie_rd == 1 && stale == 63 && reference == 65);
end
`else
always @* begin
    cover(readable && bad_e && push && |cookie_head);
    cover(readable && ok_e && push && |cookie_head);
    cover(readable && quarantine && push && pop && stale != 0);
    cover(readable && !quarantine && stale == 1 && count > 1 && bad_e);
    cover(quarantine && after_launch && !expire && pending && reply);
    cover(readable && expire && !cookie_head && bad_e);
    cover(readable && !expire && pending && !reply && ok_e);
end
`endif
endmodule
