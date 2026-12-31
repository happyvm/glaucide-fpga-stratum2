// SPDX-License-Identifier: Apache-2.0
// Recover the original T3 from the lower endpoint at the head. All
// operations are modulo 2^64. Compare directly with the captured SFD.
wire [63:0] sent_t3 = target_head[63:0] + 64'd429 - 64'd86;
wire [63:0] captured = time_rw[95:32] - 64'd86;
wire [63:0] error_ref = captured - sent_t3;
wire beyond = error_ref > 64'd429 && error_ref < (64'd0 - 64'd429);
wire signed [17:0] slip = lag - lag_head;
wire fallback = slip > 18'sd8;
wire due = reply && !launched && sfd_e && !pending;
wire compare = due && target_head[64];

always @* begin
    assert(timestamp == {t3_hi,t3_mid,t3_lo});
    assert(lower + 64'd429 == {t3_hi,t3_mid,t3_lo} + 64'd86);
    assert(now == captured);
    if (sfd_e) assert(capv == captured);
    assert(outside == beyond);
    assert(late == fallback);
    assert(missed == (target_head[64] ? beyond : fallback));
    assert(reject_w == (reply && !launched && (pending ||
           (sfd_e && (target_head[64] ? beyond : fallback)))));
    if (compare && error_ref == 64'd429) assert(!reject_w);
    if (compare && error_ref == -64'd429) assert(!reject_w);
    if (compare && error_ref == 64'd430) assert(reject_w);
    if (compare && error_ref == -64'd430) assert(reject_w);
    if (compare && error_ref == 64'h8000000000000000) assert(reject_w);
    if (due && !target_head[64]) assert(reject_w == fallback);
end
always @* if (!rst) begin
    cover(compare && sent_t3 == -64'd1 && captured == 428 && !reject_w && late);
    cover(compare && sent_t3 == -64'd1 && captured == 429 && reject_w && !late);
    cover(compare && sent_t3 == 1 && captured == -64'd428 && !reject_w && late);
    cover(compare && sent_t3 == 1 && captured == -64'd429 && reject_w && !late);
    cover(compare && captured == sent_t3 && !reject_w && time_rw[95:32] < 86);
    cover(compare && error_ref == 64'h8000000000000000 && reject_w);
    cover(due && !target_head[64] && slip == 8 && beyond && !reject_w);
    cover(due && !target_head[64] && slip == 9 && !beyond && reject_w);
    cover(due && !target_head[64] && slip == -1 && beyond && !reject_w);
    cover(reply && pending && !launched && !sfd_e && !missed && reject_w);
    cover(reply && launched && missed && pending && !reject_w);
end
endmodule
