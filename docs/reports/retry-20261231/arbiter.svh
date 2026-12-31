// SPDX-License-Identifier: Apache-2.0
// Count only arbitration opportunities for a persistent eligible
// request. Track ownership independently of st/gr until the final beat.
reg occupied = 0, owner = 0;
reg denied0 = 0, denied1 = 0;
reg [2:0] masked = 0;
wire eligible0 = r0_valid && (UDP || !reserve);
wire eligible1 = r1_valid && (!UDP || !reserve);
wire ready = !occupied && req_ready;
wire masked_offer = UDP ? r1_valid : r0_valid;
wire other = UDP ? r0_ready : r1_ready;
wire restored = UDP ? r1_ready : r0_ready;
always @(posedge clk_net) begin
    if (rst_net) begin
        occupied <= 0;
        owner <= 0;
        denied0 <= 0;
        denied1 <= 0;
        masked <= 0;
    end else begin
        assert (req_valid == (ready && (eligible0 || eligible1)));
        assert (req_valid == (r0_ready ^ r1_ready));
        assert (!(r0_ready && r1_ready));
        if (r0_ready) assert (eligible0 && req_data == r0_data);
        if (r1_ready) assert (eligible1 && req_data == r1_data);
        if (ready && eligible0 && denied0) assert (r0_ready);
        if (ready && eligible1 && denied1) assert (r1_ready);
        denied0 <= r0_valid && !r0_ready && (denied0 || (ready && eligible0));
        denied1 <= r1_valid && !r1_ready && (denied1 || (ready && eligible1));

        assert (p0_ready == (occupied && !owner && p0_valid && payload_ready));
        assert (p1_ready == (occupied && owner && p1_valid && payload_ready));
        assert (payload_valid == (p0_ready || p1_ready));
        if (payload_valid) assert (payload_data == (owner ? p1_data : p0_data));
        if (req_valid) begin
            owner <= r1_ready;
            occupied <= 1;
        end else if (payload_valid && payload_data[1]) occupied <= 0;

        if (!masked_offer || restored) masked <= 0;
        else if (reserve && other && masked != 7) masked <= masked + 1;
        cover (denied0 && r0_ready && eligible1);
        cover (denied1 && r1_ready && eligible0);
        cover (masked >= 4 && restored);
        cover (occupied && !payload_ready && (owner ? p1_valid : p0_valid));
    end
end
endmodule
