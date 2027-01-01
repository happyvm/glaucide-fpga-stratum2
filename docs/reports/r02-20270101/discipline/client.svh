// SPDX-License-Identifier: Apache-2.0
// Old RAM words may remain stored, but can no longer qualify a new measurement.
reg [3:0] rebased_rows=0, owed=0;
reg check_owed=0, check_dates=0;
reg [31:0] new_tick;
reg [15:0] tag;
always @(posedge clk_net) begin
    check_owed <= !rst_net;
    check_dates <= !rst_net && time_rw[15:0]!=last_epoch;
    new_tick <= now_t;
    tag <= time_rw[15:0];
    rebased_rows <= !rst_net && w_rebase ? (4'b1<<ix) : 0;
    owed <= (time_rw[15:0]!=last_epoch ? 15 : rebase_pending) & ~(w_rebase ? slot_bit : 0);
    if (!rst_net) begin
        assert(!check_owed || (rebase_pending==owed && last_epoch==tag));
        assert(!check_dates || (rate_at0==new_tick && rate_at1==new_tick &&
                                rate_at2==new_tick && rate_at3==new_tick));
        assert(!samples_valid || (!epoch[15] && samples_data[379:364]==epoch && rx_epoch==epoch));
        assert(!w_auth || (!epoch[15] && request_epoch[ix]==epoch && rx_epoch==epoch));
        assert(!(send_q4 || send_q6) || !s_en || !(changed || rebase_pending[ix]));
        assert(!w_rebase || (fl_we && !fl_wd[1:0] && !fl_wd[9:6] && tm_we));
        assert(((tx_anchor | awaiting_tx | tx_sampled | tx_mature) & rebased_rows)==0);
        assert(!rebased_rows[0] || (!m_last_t3[0] && !m_fl[0][1:0]));
        assert(!rebased_rows[1] || (!m_last_t3[1] && !m_fl[1][1:0]));
        assert(!rebased_rows[2] || (!m_last_t3[2] && !m_fl[2][1:0]));
        assert(!rebased_rows[3] || (!m_last_t3[3] && !m_fl[3][1:0]));
    end
end
endmodule
