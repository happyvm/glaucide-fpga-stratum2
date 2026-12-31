// SPDX-License-Identifier: Apache-2.0
// After k complete words the seeded lane holds at most (k+1)*65535.
// Bounding the high nine bits by k suffices for both lanes. Partial
// words always end the packet and clear both accumulators and n.
always @(posedge clk) begin
    if (!rst) begin
        assert (n[1:0] == 0 && n <= 1516);
        assert (a[24:16] <= n[10:2]);
        assert (b[24:16] <= n[10:2]);
        cover (take && n == 4 && last && count == 1 && a[24:16] == 1);
`ifdef FORMAL_STANDALONE_CSUM
        cover (v2 && !out_ready && v1 && v0);
`endif
    end
end
