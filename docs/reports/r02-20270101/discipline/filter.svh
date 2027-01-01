// SPDX-License-Identifier: Apache-2.0
reg took=0, stepped=0, fresh_row=0;
reg [1:0] row;
reg [15:0] tag;
reg was_sample=0;
always @(posedge clk_sync) begin
    took <= !rst_sync && take;
    stepped <= !rst_sync && advance;
    fresh_row <= !rst_sync && take && (advance || !initialized[ep]);
    tag <= take_s ? samples_data[379:364] : epoch;
    row <= ep;
    was_sample <= insert;
    if (!rst_sync) begin
        assert(!take_s || samples_data[379:364]>=epoch);
        assert(!take_m || (miss_data[17:2]==epoch && !epoch[15]));
        assert(!stats_valid || stats_data[452:437]==epoch);
        assert(!took || epoch==tag);
        assert(!stepped || (present==0 && initialized==(4'b1<<row)));
        assert(!fresh_row || (p_reach[row]==was_sample && !p_hv[row] && rm==was_sample));
        assert(!fresh_row || (um==0 && pm==0 && mcnt==0));
        cover(stepped && row==0);
        cover(stepped && row==3);
        cover(fresh_row && !was_sample);
    end
end
endmodule
