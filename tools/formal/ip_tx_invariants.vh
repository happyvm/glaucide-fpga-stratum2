// SPDX-License-Identifier: Apache-2.0
// The full shift register, including the unsent suffix, must agree
// with the request snapshot even during an arbitrary output stall.
always @(posedge clk) begin
    if (!rst && is_hdr) begin
        assert (n == 0);
`ifdef FORMAL_IPV6_TX
        assert (bad == (len == 0 || len > 1460));
        assert ({ha,hs,hd} == ({m_ha,m_hs,m_hd} << {cnt,3'b000}));
`else
        assert (bad == (len == 0 || len > 65515));
        assert ({ha,hb} == ({m_ha,m_hb} << {cnt,3'b000}));
`endif
    end
    if (!rst && is_pay) begin
        assert (!bad && len > 0 && len <= 65515);
        assert (n[1:0] == 0);
    end
end
