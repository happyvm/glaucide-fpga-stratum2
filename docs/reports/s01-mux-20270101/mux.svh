// SPDX-License-Identifier: Apache-2.0
// Check both directions of fairness using actual handshakes and a
// separate memory of each missed opportunity. Inputs may stall freely.
wire slot=!control_active && !sending && icmp_meta_ready;
wire accepted=icmp_meta_valid && icmp_meta_ready;
reg skipped_control=0, skipped_error=0, due=0, lock_error=0, lock_control=0;
reg [10:0] expected_left=0;
reg [1:0] expected_state=0;
reg [23:0] silence=0;
always @(posedge clk_net) begin
    if (rst_net) begin
        skipped_control<=0;
        skipped_error<=0;
        due<=0;
        lock_error<=0;
        lock_control<=0;
        silence<=0;
        expected_state<=0;
        expected_left<=0;
    end else begin
        assert (tx_st==expected_state && tx_st<=2);
        assert (!closed || tx_st==0);
        assert (!verified || !pending && !sending);
        assert (due==pending);
        assert (lock_error==sending && lock_control==control_active);
        assert (!(control_active && sending));
        assert (accepted==(slot && (pending || control_meta_valid)));
        assert (accepted==(control_meta_ready || send_m));
        assert (!(control_meta_ready && send_m));
        assert (!control_meta_ready || control_meta_valid);
        assert (!send_m || pending);
        if (slot && pending && control_meta_valid) assert (send_m!=last_error);
        if (skipped_control && control_meta_valid && slot) assert (control_meta_ready);
        if (skipped_error && pending && slot) assert (send_m);
        assert (!skipped_control || last_error);
        assert (!skipped_error || !last_error);
        skipped_control<=control_meta_valid && !control_meta_ready && (slot || skipped_control);
        skipped_error<=pending && !send_m && (slot || skipped_error);
        due<=verified || (pending && !send_m);
        lock_error<=send_m || (sending && !(icmp_data_valid && icmp_data_data[1]));
        lock_control<=control_meta_ready || (control_active && !(icmp_data_valid && icmp_data_data[1]));
        expected_state<=verified ? 1 : send_m ? 2 : (send && last) ? 0 : tx_st;
        if (ports && len>=8) assert (reply_len>=56 && reply_len<=1240);
        if (closed || pending || sending) assert (tx_len>=56 && tx_len<=1240);
        if (pending || sending) begin
            assert (tx_left!=0 && tx_left<=tx_len && tx_left==expected_left);
            assert ({tx_index,2'b00}+tx_left==tx_len && tx_index<310);
        end
        expected_left<=verified ? tx_len : send ? tx_left-4 : tx_left;
        if (sending) begin
            assert (icmp_data_valid==icmp_data_ready);
            assert (!send || icmp_data_data[1]==(tx_left<=4));
        end
        if (control_active)
            assert (icmp_data_valid==(control_data_valid && icmp_data_ready));
        assert (silence==cooldown);
        assert (!silence || (!closed && !tx_st));
        assert (!silence || !capture);
        silence<=(send && last) ? 24'd5000000 : (silence ? silence-1 : 0);
        cover (pending && control_meta_valid && send_m);
        cover (skipped_control && control_meta_ready);
        cover (pending && control_active);
        cover (send_m && !control_meta_valid);
        cover (sending && !icmp_data_ready);
        cover (send && last);
    end
end
endmodule
