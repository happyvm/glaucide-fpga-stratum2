// SPDX-License-Identifier: Apache-2.0
// This cap concerns the error generated locally, not pass-through ICMPv6.
always @(posedge clk_net) begin
    assert (reply_len_w>=48 && reply_len_w<=1240);
    assert (reply_len<=1240);
    assert (!ports || reply_len>=48);
    assert (tx_st<=2);
    assert (!closed || tx_st==0);
    assert (!closed || (tx_len>=48 && tx_len<=1240));
    assert (!pending || (tx_left==tx_len && tx_index==0));
    assert (!sending || !control_active);
    if (pending || sending) begin
        assert (tx_len>=48 && tx_len<=1240);
        assert (tx_left>0 && tx_left<=1240);
        assert (tx_index<310);
        assert (tx_len == {2'b0,tx_left}+{2'b0,tx_index,2'b0});
    end
    if (sending) begin
        assert (icmp_data_valid == icmp_data_ready);
        assert (icmp_data_data[1] == (tx_left<=4));
        assert (!icmp_data_data[0]);
        assert (tx_index<309 || last);
    end
    cover (prepare && reply_len_w==1240);
    cover (send_m);
    cover (send && !data_valid);
end
endmodule
