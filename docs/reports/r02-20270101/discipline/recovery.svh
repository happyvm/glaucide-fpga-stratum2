// SPDX-License-Identifier: Apache-2.0
// Remaining consecutive observations, specified from the public input record.
reg [1:0] needed = 0;
reg opening = 0;
reg [4:0] delay=0;
wire [63:0] magnitude = sel_data[489] ? -sel_data[489:426] : sel_data[489:426];
wire [65:0] jitter3 = {2'b0,sel_data[425:362]} * 3;
wire tolerated = magnitude <= 549755814 && (magnitude <= 4294967 || magnitude <= jitter3);
wire changed_time = time_rw[15] || observed_epoch != time_rw[15:0] || leaps_valid;
wire panic = ev && st!=0 && magnitude > (64'd1000 << 32);
always @(posedge clk_sync) begin
    if (rst_sync) begin
        needed <= 0;
        delay <= 0;
        opening <= 0;
    end else begin
        if (panic) delay <= 16;
        else if (delay!=0) delay <= delay-1;
        if (panic) needed <= 2;
        else if (needed!=0) begin
            if (changed_time || (sel_ready && eligible && !sel_data[492])) needed <= 2;
            else if (ev) needed <= tolerated ? needed - 1 : 2;
        end
        opening <= needed==1 && !changed_time && ev && tolerated;
        assert(needed<=2);
        assert(delay<=16 && (delay==0 || needed!=0));
        assert(!delay || needed!=1 || ph==6 || (ph==1 && {1'b0,cnt}+{1'b0,delay}<=16));
        assert(panic_hold==(needed!=0));
        assert(panic_first==(needed==1));
        assert(needed==0 || (state==5 && !synced && !step_en && st!=0));
        assert(needed==0 || st!=3);
        assert(!opening || (!panic_hold && st==4));
        assert(!ev || (sel_data[508:493]==time_rw[15:0] && !time_rw[15] && !stale));
        assert(!ev || !tolerated || proc);
        assert(!changed_time || !synced);
        cover(needed==2 && !synced);
        cover(needed==1 && !synced && st==4);
        cover(opening && synced);
    end
end
endmodule
