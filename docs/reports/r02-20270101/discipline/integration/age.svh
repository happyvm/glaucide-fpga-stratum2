// SPDX-License-Identifier: Apache-2.0
// Check the observable 32.32 dates without duplicating the slice comparator.
// A reset cancels the comparison. The stored exponent is zero at start-up
// and 4..10 after an accepted correction.
wire [63:0] age_q32 = time_rw[95:32] - corrected_at;
wire [63:0] limit_q32 = (64'd8 << 32) << pl;
// Look only at the two output dates to distinguish an actual renewal
// from a candidate that was discarded or already used.
reg age_valid=0, expired=0, previously_locked=0;
reg [63:0] previous_time;
wire renewed_lock = previously_locked && corrected_at == previous_time;
always @(posedge clk_sync) begin
    if (rst_sync) age_valid<=0;
    else begin
        assert(pl == 0 || (pl >= 4 && pl <= 10));
        if (age_valid) assert(x8 == (expired && !renewed_lock));
        previous_time<=time_rw[95:32];
        previously_locked<=synced;
        age_valid<=1;
        expired<=age_q32>=limit_q32;
    end
end
endmodule
