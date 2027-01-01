// SPDX-License-Identifier: Apache-2.0
// Ask for the minimum period of the selected slot independently of ptN.
// Use modular 64 Hz differences, with arbitrary old ptN and anchor.
wire [15:0] backed = {kx3,kx2,kx1,kx0};
wire [7:0] floor_poll = poll_log2 < 4 ? 4 : poll_log2 > 17 ? 17 : poll_log2;
wire [7:0] p = backed[ix*4+:4] > floor_poll ? backed[ix*4+:4] : floor_poll;
wire [31:0] duration = 32'd64 << p;
wire [31:0] start_at = tx_anchor[ix] ? m_t1[ix][57:26] : m_tm[ix][95:64];
wire [31:0] interval = time_rw[89:58] - start_at;
wire single_due = group_w == 0 && m_fl[ix][2] && m_fl[ix][5:3]==7;
wire proposal = sc_fire_n || sc_lkp_n;
(* keep *) wire checked =
    (!proposal || exponent >= p) &&
    (!(single_due && sc_fire_n) || interval >= duration) &&
    (!(single_due && s_en && !f_out && !f_pend && exponent==p) ||
        sc_fire_n == (interval >= duration)) &&
    (!(proposal && group_w!=0) || (group_elapsed >= duration && !(|(group_w & awaiting_tx))));
