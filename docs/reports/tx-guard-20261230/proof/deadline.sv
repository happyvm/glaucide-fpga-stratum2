// SPDX-License-Identifier: Apache-2.0
// The command oracle uses ports only. Four state probes make the history
// relation inductive. No model of the calendar or servo.
// All snapshots can change on each edge. In particular two samples of
// the same second may have arbitrary fractions and correspond to new votes.
module deadline(
    input clk, input reset,
    input [95:0] now, input [31:0] midnight,
    input [1:0] vote, input [1:0] published,
    input [5:0] raw_status, input [95:0] correction, input priority_step
);
    wire [7:0] status;
    wire [95:0] step;
    wire pulse, command;
    wire [15:0] tag;
    wire [1:0] armed;
    wire consumed;
    wire [31:0] armed_day, consumed_day;
    arty_top_core_sync_engine_leap_apply dut(
        .clk_sync(clk), .rst_sync(reset), .rst(reset), .time_rw(now),
        .boundary(midnight), .clock_li(vote), .li(published),
        .stratum({2'd0,raw_status}), .servo_step(correction), .servo_pulse(priority_step),
        .status(status), .step(step), .pulse(pulse),
        .leaps_data(tag), .leaps_valid(command), .leaps_ready(1'b1),
        .probe({armed,armed_day,consumed,consumed_day}));

    wire [31:0] seconds = now[95:64];
    wire [31:0] remaining = midnight - seconds;
    reg have_prior = 0, have_command = 0;
    reg [31:0] previous_boundary, previous_seconds, last_command;
    reg [1:0] previous_vote;
    wire same_day = have_prior && midnight == previous_boundary;
    wire spent = have_command && last_command == midnight;
    wire first = same_day && previous_seconds != seconds && previous_seconds != midnight;
    wire insert = (vote == 1 && remaining == 0);
    wire remove_second = (vote == 2 && remaining == 1);
    wire expected = first && previous_vote == vote && !spent && !priority_step &&
                    (insert || remove_second);
    wire [31:0] prior_remaining = previous_boundary - previous_seconds;
    wire prior_live = have_prior && (!have_command || last_command != previous_boundary);
    wire prior_insert = previous_vote == 1 && prior_remaining != 0;
    wire prior_delete = previous_vote == 2 && prior_remaining > 1;
    always @(posedge clk) begin
        if (reset) begin
            have_prior <= 0;
            have_command <= 0;
        end else begin
            // These are assertions, never assumptions on the controller.
            assert (consumed == have_command);
            if (have_command) assert (consumed_day == last_command);
            assert (armed == ((prior_live && (prior_insert || prior_delete)) ? previous_vote : 2'd0));
            if (armed != 0) assert (armed_day == previous_boundary);
            assert (command == expected);
            assert (pulse == (expected || priority_step));
            assert (status[5:0] == raw_status);
            if (command) begin
                assert (tag == now[15:0]);
                assert (step == (insert ? -(96'd1 << 64) : (96'd1 << 64)));
                have_command <= 1;
                last_command <= midnight;
            end else assert (step == correction);
            if (remaining == 0 || spent || command) assert (status[7:6] == 0);
            if (remaining == 1) assert (status[7:6] != 2);
            cover (command && insert && raw_status[5] && published == 0);
            cover (command && remove_second && raw_status[5] && published == 2);
            cover (first && !spent && !priority_step && vote == 0 &&
                   previous_vote == 1 && remaining == 0 && !command);
            cover (same_day && !spent && !priority_step && remove_second &&
                   previous_vote == 2 && previous_seconds == seconds && !command);
            cover (spent && insert && first && previous_vote == 1 && !command);
            cover (first && remove_second && previous_vote == 2 && !spent && priority_step && !command);
            cover (command && have_command && last_command != midnight);
            previous_vote <= vote;
            previous_seconds <= seconds;
            previous_boundary <= midnight;
            have_prior <= 1;
        end
    end
endmodule
