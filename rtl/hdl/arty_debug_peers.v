// SPDX-License-Identifier: Apache-2.0
// Passive association telemetry, in the same clock domain as the filter.
// Age is monotonic elapsed seconds since a received sample, independent of NTP steps.
module arty_debug_peers #(
    parameter integer CLOCK_HZ = 25_000_000
) (
    input wire clk, rst,
    input wire [15:0] epoch,
    input wire sample_fire, stat_fire, select_fire,
    input wire [379:0] sample_data,
    input wire [452:0] stat_data,
    input wire [508:0] select_data,
    output wire [287:0] snapshot
);
    reg [19:0] state [0:3];
    reg [31:0] age [0:3];
    reg [3:0] selected;
    reg [15:0] last_epoch;
    reg [$clog2(CLOCK_HZ+1)-1:0] tick;
    wire second = tick == CLOCK_HZ-1;
    integer i;
    always @(posedge clk) begin
        if (rst || epoch[15] || epoch != last_epoch) begin
            tick <= 0;
            last_epoch <= epoch;
            selected <= {epoch[0], 3'b0};
            for (i=0; i<4; i=i+1) begin
                state[i] <= 0;
                age[i] <= 32'hffffffff;
            end
        end else begin
            if (second) tick <= 0;
            else tick <= tick + 1'b1;
            for (i=0; i<4; i=i+1) begin
                if (sample_fire && sample_data[379:364] == epoch && sample_data[363:362] == i)
                    age[i] <= 0;
                else if (second && age[i] != 32'hffffffff)
                    age[i] <= age[i] + 1'b1;
                if (stat_fire && stat_data[452:437] == epoch && stat_data[436:435] == i)
                    state[i] <= {stat_data[437], stat_data[434], stat_data[177:160]};
            end
            if (select_fire && select_data[508:493] == epoch)
                selected <= select_data[493:490];
        end
    end
    assign snapshot = {12'b0,state[0],age[0],12'b0,state[1],age[1],
                       12'b0,state[2],age[2],12'b0,state[3],age[3],28'b0,selected};
endmodule
