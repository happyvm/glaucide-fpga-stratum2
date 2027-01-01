// SPDX-License-Identifier: Apache-2.0
// Observe any one association, including a completion for it while
// the controller is working on a different association.
(* anyconst *) reg [1:0] watch;
wire mine = ix == watch;
wire [3:0] sent_slots = {m_fl[3][0], m_fl[2][0], m_fl[1][0], m_fl[0][0]};
wire [3:0] building = is_pay && k == 44 ? (4'b1 << cs) : 0;
wire [3:0] my_mask = 4'b1 << watch;
wire waiting = awaiting_tx[watch];
wire own_return = stamp_present && waiting && tx_stamp[127:64] == m_org[watch];
wire [3:0] same_nonce = {
    awaiting_tx[3] && (m_org[3] == tx_stamp[127:64]),
    awaiting_tx[2] && (m_org[2] == tx_stamp[127:64]),
    awaiting_tx[1] && (m_org[1] == tx_stamp[127:64]),
    awaiting_tx[0] && (m_org[0] == tx_stamp[127:64])
};
wire grant = stamp_present && same_nonce == my_mask;
wire expired_here = mine && (w_rebase || w_dl);
reg check_next = 0, expected_pending = 0, expected_anchor = 0;
reg [63:0] expected_nonce, expected_t1;
reg [1:0] periods = 0;
always @(posedge clk_net) begin
    check_next <= !rst_net;
    expected_pending <= (waiting && !expired_here && !grant) || (mine && w_t40);
    expected_nonce <= (mine && w_t40) ? nonce : m_org[watch];
    expected_t1 <= grant ? tx_stamp[63:0] : m_t1[watch];
    expected_anchor <= (tx_anchor[watch] || grant) && !(mine && (tm_we || w_dis));
    if (rst_net || !waiting || expired_here || grant)
        periods <= 0;
    else if (tx_period && periods < 2)
        periods <= periods + 1;
    if (!rst_net) begin
        // Control invariants independent of packet timing and nonce values.
        assert(!cmac && !s_v6);
        assert(!(is_lkp || is_lwt || is_req || is_pay || is_sign) || active);
        assert(!scan_decide || active || !scan_action[4:3]);
        assert(!(is_lkp || is_lwt || is_req) || !tx_pending);
        assert(!is_pay || (k <= 44 && k[1:0] == 0));
        assert(!is_sign);
        assert(!is_pay || k == 44 || !tx_pending);
        assert(!awaiting_tx || active);
        assert((awaiting_tx & ~(sent_slots | building)) == 0);
        assert(!(scan_decide && tx_pending) ||
            (!scan_action[4:3] && !scan_action[1:0] && (!scan_action[2] || tx_mature[ix])));
        assert(!(is_rx && hit || is_chk || is_verify || is_verify_done || (is_miss && kd)) ||
            server_slots == (4'b1 << cs));
        assert(!(is_miss && (kd || kr)) || !tx_pending);
        assert(!(is_lkp || is_lwt) || !(kr || kd));
        assert((tx_anchor & awaiting_tx) == 0);
        assert(!is_verify && !is_verify_done);
        if (is_chk && rx_confirmed && anchored) assert(rx_t1 == m_t1[ix]);
        if (w_auth) assert(anchored && rx_confirmed && !tx_pending);
        assert(periods <= 2 && (!periods || waiting));
        assert(tx_sampled[watch] == (periods > 0));
        assert(tx_mature[watch] == (periods == 2));
        // A live association keeps its identity until a qualified retirement.
        if (waiting && mine) begin
            assert(!(w_t40 || w_deny || w_dis || send_q4 || send_q6));
            assert(!(w_rebase || w_dl) || periods == 2);
        end
        if (w_t40) assert(pay4_valid && pay4_data[37:6] == nonce[63:32]);
        if (w_sent) assert(k == 44 && pay4_valid && pay4_data[37:6] == m_org[ix][31:0]);
        // The confirmation may be arbitrary, including a duplicated nonce.
        assert(hits == same_nonce);
        assert(write_t1 == (stamp_present && $onehot(same_nonce)));
        assert((write_t1 && t1_slot == watch) == grant);
        assert(anchors[watch] == grant);
        if (own_return && write_t1) assert(t1_slot == watch);
        if (check_next) begin
            assert(waiting == expected_pending);
            assert(m_org[watch] == expected_nonce);
            assert(m_t1[watch] == expected_t1);
            assert(tx_anchor[watch] == expected_anchor);
        end
    end
end
endmodule
