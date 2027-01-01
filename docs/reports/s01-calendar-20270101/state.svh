// SPDX-License-Identifier: Apache-2.0
// Check the guard independently of selection, servo quality and published LI.
wire [31:0] left = calendar_boundary-time_rw[95:64];
wire pre = calendar_window && (left==1 || left==2) && time_rw[63:58]==63;
reg [4:0] hold_count = 0;
// Timing of calendar reduction, independently of the Gregorian test vectors.
reg [31:0] last_sec=0;
reg [4:0] stable=0;
reg [32:0] frozen=0;
reg check_frozen=0;
always @(posedge clk_sync) begin
    if (rst_sync) begin
        check_frozen<=0;
        stable<=0;
    end else begin
        assert (calendar_valid==(stable!=0));
        if (stable!=0) begin
            assert (last_sec==calendar_second);
            assert (calendar_stage==(stable==18 ? 31 : 17-stable));
        end
        if (check_frozen) assert (frozen=={calendar_window,calendar_boundary});
        check_frozen<=stable==18;
        frozen<={calendar_window,calendar_boundary};
        last_sec<=time_rw[95:64];
        stable<=last_sec!=time_rw[95:64] ? 1 : stable==18 ? 18 : stable+1;
    end
end
always @(posedge clk_sync) begin
    if (rst_sync) hold_count<=0;
    else begin
        assert (s_st<=14 && p1_st<=15 && p2_st<=15 && o_st<=15);
        assert (closing==pre);
        assert (hold_count==tx_guard);
        assert (stratum[5]==(hold_count!=0));
        hold_count<=pre ? 31 : hold_count==0 ? 0 : hold_count-1;
        cover (pre && left==2);
        cover (pre && left==1);
        cover (!pre && hold_count==31);
    end
end
endmodule
