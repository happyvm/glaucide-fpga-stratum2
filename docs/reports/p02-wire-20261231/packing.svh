// SPDX-License-Identifier: Apache-2.0
// Validate the CRC inputs and the complete sequence of words emitted around
// the two CRC functions. The result of each verified function is arbitrary
// here, so no lucky value of the checksum can hide a packing error.
function automatic [31:0] valid_bytes(input [2:0] len);
    valid_bytes = 32'hffffffff << (8*(4-len));
endfunction
reg [31:0] saved_word = 0, residue = 0;
reg [2:0] lanes = 0;
reg [15:0] length = 0;
reg [2:0] mode = 0;
wire [2:0] width = inp_data[5:2] == 8 ? 1 : inp_data[5:2] == 12 ? 2 :
                   inp_data[5:2] == 14 ? 3 : 4;
wire [31:0] clean = inp_data[37:6] & valid_bytes(width);
wire [15:0] through = length + width;
wire short_end = inp_data[1] && through < 60;
wire [31:0] checksum = ~{residue[7:0],residue[15:8],residue[23:16],residue[31:24]};
wire [63:0] combined = {saved_word,32'b0} | ({32'b0,checksum} << (8*(4-lanes)));
wire [3:0] final_mask = 4'hf << (4-lanes);
wire [31:0] metadata = {31'd0,lanes == 2 && real_time && compare_t3};
always @(posedge clk_net) begin
    assert (mode == st && length == count);
    assert (!length || residue == crc);
    assert (mode <= 4);
    if (mode == 2 || mode == 4) begin
        assert (n == lanes && lanes >= 1 && lanes <= 4);
        assert (saved_word == data && (saved_word & ~valid_bytes(lanes)) == 0);
    end
    if (rst_net) begin
        mode <= 0;
        length <= 0;
    end else if (mode == 0 && inp_valid && out_ready) begin
        assert (base == (length == 0 ? 32'hffffffff : residue));
        assert (crc_word_data_1 == (short_end ? clean : inp_data[37:6]));
        assert (crc_word_keep_2 == (short_end ? 4'hf : inp_data[5:2]));
        residue <= crc_input;
        if (inp_data[0]) begin
            assert (out_valid && out_data[1:0] == 3 && finished);
            length <= 0;
        end else if (!inp_data[1] || short_end) begin
            length <= length + 4;
            assert (out_valid && out_data == {clean,6'h3c});
            if (short_end) mode <= length == 56 ? 3 : 1;
        end else begin
            assert (!out_valid);
            length <= through;
            lanes <= width;
            saved_word <= clean;
            mode <= 2;
        end
    end else if (mode != 0 && out_ready) begin
        assert (out_valid);
        case (mode)
            1: begin
                assert (out_data == {32'd0,6'h3c});
                length <= length + 4;
                residue <= crc_zeros;
                if (length == 56) mode <= 3;
            end
            2: begin
                assert (out_data == {combined[63:32],6'h3c});
                mode <= 4;
            end
            3, 4: begin
                if (mode == 3) assert (out_data == {checksum,6'h3e});
                if (mode == 4) assert (out_data == {(combined[31:0] | metadata),final_mask,2'b10});
                assert (body_len == length && finished);
                length <= 0;
                mode <= 0;
            end
        endcase
    end else assert (!out_valid && !inp_ready && !finished);
end
always @(posedge clk_net) if (!rst_net && out_ready && mode == 4) begin
    cover (lanes == 1);
    cover (lanes == 2 && real_time && compare_t3);
    cover (lanes == 3);
    cover (lanes == 4);
end
