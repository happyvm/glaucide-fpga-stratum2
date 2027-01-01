// SPDX-License-Identifier: Apache-2.0
always @(posedge clk) if (!rst) begin
    assert ((p_trim^32'h80000000)>=32'h7a80a008);
    assert ((p_trim^32'h80000000)<=32'h857f5ff8);
    assert (inc>=96'h2aed9e6469 && inc<=96'h2af89d2459);
    assert (next_w==time_rw+inc+step);
    cover (inc==96'h2af89d2459);
    cover (inc==96'h2aed9e6469);
end
endmodule
