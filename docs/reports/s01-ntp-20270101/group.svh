// SPDX-License-Identifier: Apache-2.0
// Bind an unambiguous stamp to all groups containing the slot.
// The original timeout proof leaves hits arbitrary, so no uniqueness
// claim about nonces or peer configuration is needed in this lemma.
reg [3:0] update_groups=0;
reg [31:0] expected_time;
always @(posedge clk_net) begin
    expected_time<=now_t;
    update_groups<=rst_net ? 0 : {|(rate_set3 & anchors), |(rate_set2 & anchors),
                                  |(rate_set1 & anchors), |(rate_set0 & anchors)};
    if (!rst_net) begin
        if (|(group_w & awaiting_tx)) assert (!rate_open);
        if (stamp_present && $onehot(hits)) assert (anchors==hits);
        assert ((refresh & anchors)==anchors && (retire & anchors)==anchors);
        if (update_groups[0]) assert (rate_at0==expected_time);
        if (update_groups[1]) assert (rate_at1==expected_time);
        if (update_groups[2]) assert (rate_at2==expected_time);
        if (update_groups[3]) assert (rate_at3==expected_time);
    end
end
endmodule
