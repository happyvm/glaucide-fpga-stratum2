// SPDX-License-Identifier: Apache-2.0
// The standalone formal_gen selector is the plain server. Do not
// transfer these state or length invariants to the mixed profile.
wire [319:0] saved_image = {m_ra,m_rb,m_rc};
wire [319:0] live_image = {ra,rb,rc};
always @(posedge clk) begin
    if (!rst) begin
        assert (st <= 4 && !signed_w && length == 48);
        assert (!bucket_ready || hs == 16);
        assert (!hash_ready || bucket_ready);
        if (ok0 || (is_wait && valid)) begin
            assert (m_b0[2:0] == 3 && (vn == 3 || vn == 4));
            assert (m_b0[5:3] == vn);
        end
        if (is_meta || is_out) assert (m_go);
        if (is_meta) assert (live_image == saved_image);
        if (is_out) begin
            assert (k <= 44 && !k[1:0]);
            if (k <= 40) assert (live_image == (saved_image << {k,3'b000}));
            if (k == 44) assert (ra[127:96] == m_t3[31:0]);
        end
        assert (!rx_stale && !abort_reply && !cancel_m && !abort);
    end
end
