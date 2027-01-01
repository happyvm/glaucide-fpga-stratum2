// SPDX-License-Identifier: Apache-2.0
reg stepped=0;
reg [15:0] tag;
reg [3:0] mask;
always @(posedge clk_sync) begin
    stepped <= !rst_sync && advance;
    tag <= stats_data[452:437];
    mask <= stats_data[452] ? 0 : (4'b1 << stats_data[436:435]);
    if (!rst_sync) begin
        assert(!take || stats_data[452:437]>=epoch);
        assert(!stepped || (epoch==tag && !ok && !ever && !prev_v));
        assert(!stepped || (present & ~mask)==0);
        assert(!stepped || (mask[0] || !refs0) && (mask[1] || !refs1)
                       && (mask[2] || !refs2) && (mask[3] || !refs3));
        assert(!selected_valid || selected_data[508:493]==epoch);
        cover(stepped && present==1);
        cover(stepped && present==8);
        cover(stepped && !mask);
    end
end
endmodule
