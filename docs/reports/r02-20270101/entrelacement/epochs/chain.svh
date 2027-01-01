// SPDX-License-Identifier: Apache-2.0
module drain(input clk_sync, input [95:0] time_rw, input [31:0] boundary,
             input [1:0] vote, input [508:0] sv_rx_data, input sv_rx_valid,
             input [7:0] poll_log2);
wire rst_sync=0, rst=0;
wire sv_rx_ready, ssync, servo_pulse, step_en;
wire [1:0] leap=0;
wire [7:0] raw_stratum=0, stratum;
wire [95:0] step, servo_step;
wire [2:0] state_o;
wire [31:0] trim;
wire [63:0] corrected;
wire spike, startup, accepted, waiting, needs;
wire [15:0] waiting_tag;
reg [2:0] ok=0;
wire [1:0] clock_li=ok[2] ? vote : 3;
@PATH

// The two proven positions of a command in the returning SYNC snapshots.
// Epoch values need not count upwards. They can jump by arbitrary deltas.
(* anyconst *) reg skew;
reg [7:0] flight=0;
wire [7:0] live=skew ? {1'b0,flight[6:0]} : flight;
wire arrival=skew ? flight[6] : flight[7];
reg [15:0] prev_epoch=0;
reg [31:0] prev_sec=0;
reg [2:0] crossings=0;
wire change=time_rw[95:64]!=prev_sec;
reg [2:0] relock=0;
reg previous_li=0, fresh=0, had_command=0, had_li=0;
always @(posedge clk_sync) begin
    ok<={ok[1:0],ssync};
    flight<={flight[6:0],step_en};
    relock<={relock[1:0],arrival};
    prev_epoch<=time_rw[15:0];
    prev_sec<=time_rw[95:64];
    assume((time_rw[15:0]!=prev_epoch)==arrival);
    // Without a step, four SYNC periods cannot cross two whole seconds.
    assume(arrival || !change || !crossings);
    crossings<=arrival ? 0 : {crossings[1:0],change};

    previous_li<=leaps_tx_valid;
    assert(leaps_tx_ready && leaps_rx_valid==previous_li);
    assert(!previous_li || (leaps_rx_data==prev_epoch && live[0]));
    assert(!live || !(live & (live-1)));
    assert(!(live || relock) || had_command);
    assert(!live[0] || previous_li || (waiting && needs && waiting_tag==prev_epoch));
    assert(!live[7:1] || (waiting && needs && waiting_tag==prev_epoch));
    assert(!live || !ssync);
    assert(!live[7:1] || !ok[0]);
    assert(!live[7:2] || !ok[1]);
    assert(!live[7:3] || !ok[2]);
    assert(!relock[0] || !ok);
    assert(!relock[1] || !ok[2:1]);
    assert(!relock[2] || !ok[2]);
    assert(!previous_li || crossings[0]);
    assert(!live || !step_en);
    assert(!relock || !step_en);
    if (arrival || accepted) fresh<=accepted;
    if (step_en) had_command<=1;
    if (leaps_tx_valid) had_li<=1;
    assert(fresh || needs || startup);
    assert(!startup || !spike);
    assert(!ssync || fresh);
    assert(!ok[2] || fresh);
    assert(!leaps_tx_valid || fresh);
    assert(!(had_command || fresh) || !startup);
    assert(!servo_pulse || (!had_command && !fresh));
    cover(had_command && !had_li && leaps_tx_valid);
    cover(had_li && leaps_tx_valid && skew);
    cover(had_li && leaps_tx_valid && !skew);
end
endmodule
