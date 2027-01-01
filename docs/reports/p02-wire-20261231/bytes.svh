// SPDX-License-Identifier: Apache-2.0
// Keep the original word, not the shifter output. Select its next valid
// lane by position, including simultaneous final-byte send and refill.
reg [31:0] original = 0;
reg [2:0] width = 0, pos = 0;
reg ends_here = 0;
wire remain = width != pos;
wire deliver = remain && out_ready;
wire final_lane = width == pos + 1;
wire refill = inp_valid && (!remain || (deliver && final_lane));
wire [7:0] reference = original[31-8*pos -: 8];
always @(posedge clk_tx) begin
    assert (pos <= width && width <= 4);
    assert (n == width-pos);
    assert (!remain || (last == ends_here && data == original << (8*pos)));
    assert (out_valid == deliver && inp_ready == refill);
    if (deliver) assert (out_data == {reference, ends_here && final_lane, 1'b0});
    if (rst_tx) begin
        width <= 0;
        pos <= 0;
    end else if (refill) begin
        original <= inp_data[37:6];
        width <= inp_data[5:2]==8 ? 1 : inp_data[5:2]==12 ? 2 : inp_data[5:2]==14 ? 3 : 4;
        ends_here <= inp_data[1];
        pos <= 0;
    end else if (deliver) pos <= pos+1;
end
