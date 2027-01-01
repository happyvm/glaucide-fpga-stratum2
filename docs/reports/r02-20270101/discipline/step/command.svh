// SPDX-License-Identifier: Apache-2.0
// Check command and publication against independently tracked witnesses.
// Selection validity and metadata are checked in the upstream proof.
reg saved=0, blocked=0, expected=0, commanded=0;
reg [31:0] stamp=0, embargo=0;
reg [63:0] accepted_offset=0;
reg [15:0] stamp_epoch=0;
wire [63:0] current=sel_data[489:426];
wire [63:0] size=current[63] ? -current : current;
wire [63:0] change_in_offset=current-accepted_offset;
wire [63:0] spread=change_in_offset[63] ? -change_in_offset : change_in_offset;
wire [31:0] sample_sec=sel_data[540:509];
wire [31:0] elapsed_sec=sample_sec-stamp;
wire [31:0] local_sec=time_rw[95:64];
wire [31:0] transit=local_sec-sample_sec;
wire [31:0] since_jump=local_sec-embargo;
wire discontinuity=leaps_valid || time_rw[15] || time_rw[15:0]!=observed_epoch;
wire majority_ok=!discontinuity && sel_data[542] && !sel_data[289:288] && transit<=1;
wire recent_vote=ev && majority_ok;
wire corroborated=sel_ready && sel_valid && eligible && sel_data[492] &&
                  sel_data[543] && st==2 && !small_spike;
wire qualifying=(ev || corroborated) && majority_ok && sel_data[541] && !need_correction && st!=0 &&
    !panic_hold && !blocked && time_rw[15:0]<32767 && size>549755814 && size<=(64'd1000<<32);
wire matches_old=saved && spread<=34359738 && elapsed_sec<=192;
wire service=qualifying && matches_old && elapsed_sec>=66 && st==2 && !small_spike;
wire veto=sel_ready && eligible && (!sel_data[492] || !sel_data[541] ||
          !sel_data[542] || sel_data[289:288]!=0);
wire reopened=recent_vote && proc && size<=4294967 &&
              (!panic_hold || panic_first) && !since_jump[31] && since_jump!=0;
always @(posedge clk_sync) begin
    if (rst_sync) begin
        saved<=0;
        blocked<=0;
        expected<=0;
        commanded<=0;
    end else begin
        assert(armed_step==saved);
        if (saved) begin
            assert(witness_second==stamp && witness_offset==accepted_offset);
            assert(observed_epoch==stamp_epoch);
        end
        assert(requalify==blocked);
        assert(!blocked || (witness_second==embargo && !synced && !armed_step));
        assert(confirmed==service);
        assert(!proc || (ev && !stale));
        assert(!service || !stale || corroborated);
        assert(step_en==expected);
        assert(!commanded || (blocked && need_correction && step_wait && !panic_hold));
        assert(!service || (!proc && !synced && stamp_epoch==time_rw[15:0]));
        expected<=service || (ev && st==0 && size>549755814);
        commanded<=service;
        if (discontinuity || veto || ((ev || corroborated) && !qualifying)) saved<=0;
        if (qualifying && !matches_old) begin
            saved<=1;
            stamp<=sample_sec;
            stamp_epoch<=time_rw[15:0];
            accepted_offset<=current;
        end
        if (service) begin
            saved<=0;
            blocked<=1;
            embargo<=local_sec;
        end else if (reopened) blocked<=0;
        cover(service && current[63]);
        cover(service && !current[63]);
        cover(blocked && reopened);
    end
end
endmodule
