// SPDX-License-Identifier: Apache-2.0
// Cover only. One second per four SYNC edges deliberately accelerates
// the controller while respecting both natural crossing constraints.
reg [8:0] tick=0;
wire [15:0] label=tick>=328 ? 1 : 0;
wire [31:0] reading=(tick>>2) - (tick>=328 ? 5 : 0);
wire [63:0] delta=(tick==56 || tick==320) ? (64'hfffffffb00000000) : 0;
reg during_repeat=0, issued=0, pulse_seen=0, resumed=0;
always @(posedge clk_sync) begin
    tick<=tick+1;
    assume(skew && poll_log2==4);
    assume(vote==(tick>=392 ? 1 : 0) && boundary==94);
    assume(sv_rx_valid==(tick==0 || tick==56 || tick==320 || tick==329 || tick==388));
    assume(sv_rx_data=={2'b11, reading, label, 1'b1, 2'b0, delta,
                         362'b0, reading, 32'b0});
    assume(time_rw=={reading, 48'b0, label});
    if (service) issued<=1;
    if (issued && servo_pulse && step_en && step=={64'hfffffffb00000000,32'b0})
        pulse_seen<=1;
    if (pulse_seen && blocked && accepted && label==1 && reading<80)
        during_repeat<=1;
    if (during_repeat && !blocked && ssync && reading>80) resumed<=1;
    cover(resumed && leaps_tx_valid && !servo_pulse);
end
endmodule
