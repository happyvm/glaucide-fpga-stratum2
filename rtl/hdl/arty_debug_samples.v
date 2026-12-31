// SPDX-License-Identifier: Apache-2.0
// Passive taps on the three transactions in the 25 MHz clock domain.
// Each record keeps its own sequence, peer, epoch and validity. A slower
// snapshot reader can distinguish repeated snapshots from new samples.
module arty_debug_samples (
    input wire clk, rst,
    input wire sample_fire, stat_fire, servo_fire,
    input wire [379:0] sample_data,
    input wire [452:0] stat_data,
    input wire [508:0] servo_data,
    output wire [543:0] snapshot
);
    reg [159:0] raw;
    reg [223:0] filtered;
    reg [159:0] servo;
    always @(posedge clk) begin
        if (rst) begin
            raw <= 0;
            filtered <= 0;
            servo <= 0;
        end else begin
            // Keep the UART format. Header = {epoch parity, valid, peer[1:0], sequence[27:0]}.
            // Values are full NTP 32.32. Only offsets are signed.
            if (sample_fire)
                raw <= {sample_data[364], 1'b1, sample_data[363:362],
                        raw[155:128] + 1'b1, sample_data[361:234]};
            if (stat_fire)
                filtered <= {stat_data[437], stat_data[434], stat_data[436:435],
                             filtered[219:192] + 1'b1, stat_data[433:306], stat_data[241:178]};
            if (servo_fire)
                servo <= {servo_data[493:490], servo[155:128] + 1'b1, servo_data[489:362]};
        end
    end
    assign snapshot = {raw, filtered, servo};
endmodule
