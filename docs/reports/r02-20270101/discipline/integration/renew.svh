// SPDX-License-Identifier: Apache-2.0
// Accelerate the clock only in the witnesses and the negative control.
// First let the servo finish processing an accepted update.
(* anyconst *) reg repeat_t4;
reg [6:0] tick=0;
wire [31:0] reading=tick<64 ? 1 : 513;
wire [31:0] sample_time=repeat_t4 ? 1 : reading;
always @(posedge clk_sync) begin
    tick<=tick+1;
    assume(!rst_sync && !leaps_valid && poll_log2==6);
    assume(sel_valid==(tick==0 || tick==64));
    assume(sel_data=={2'b11, reading, 16'b0, 1'b1, 2'b0, 64'b0,
                      362'b0, sample_time, 32'b0});
    assume(time_rw=={reading, 64'b0});
    cover(tick==65 && !repeat_t4 && renewed_lock && expired && synced);
    cover(tick==65 && repeat_t4 && previously_locked && expired && !synced);
end
endmodule
