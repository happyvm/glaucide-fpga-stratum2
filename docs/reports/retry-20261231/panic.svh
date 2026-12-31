// SPDX-License-Identifier: Apache-2.0
module response(input clk_sync, input [508:0] selection, input valid, input [508:0] status_sel, input status_valid, input [15:0] leaps, input leap_valid,
    input [7:0] poll, input [7:0] precision, input [127:0] peers, input [95:0] time_rw, output panic_event, output checked);
    wire rst_sync = 0;
    wire good, update, ssync, synced, jump;
    wire [63:0] corrected;
    wire [2:0] state_o;
    wire [7:0] stratum;
    wire [1:0] leap;
    arty_top_core_sync_engine_servo servo(
        .clk_sync(clk_sync),.rst_sync(rst_sync),.rst(1'b0),
        .time_rw(time_rw),.sel_data(selection),.sel_valid(valid),.leaps_data(leaps),.leaps_valid(leap_valid),
        .poll_log2(poll),.update(update),.state(state_o),.synced(ssync),.step_en(jump),.corrected_at(corrected));
    arty_top_core_sync_engine_state status(
        .clk_sync(clk_sync),.rst_sync(rst_sync),.rst(1'b0),
        .time_rw(time_rw),.corrected_at(corrected),.servo_synced(ssync),.good(good),
        .precision(precision),.peer_ref0(peers[31:0]),.peer_ref1(peers[63:32]),
        .peer_ref2(peers[95:64]),.peer_ref3(peers[127:96]),
        .sel_data(status_sel),.sel_valid(status_valid),
        .synced(synced),.leap(leap),.stratum(stratum));
    wire [63:0] delta = selection[489:426];
    wire [63:0] absolute = delta[63] ? -delta : delta;
    assign panic_event = update && state_o != 0 && absolute > (64'd1000 << 32);
    reg [3:0] events;
    reg [2:0] lack, expected;
    reg [2:0] immediate;
    always @(posedge clk_sync) begin
        events <= {events[2:0],panic_event};
        expected <= {expected[1:0],good};
        lack <= {lack[1:0], !ssync};
        immediate <= {immediate[1:0], events[0] && (state_o != 5 || ssync || jump)};
    end
    // Bit 5 of the internal stratum bus is the separate inhibit flag.
    assign checked = (synced == expected[2]) && !immediate[2] && (!(lack[2] || events[3]) ||
        (!synced && leap == 3 && (stratum & 8'hdf) == 16));
endmodule
