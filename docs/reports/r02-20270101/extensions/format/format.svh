// SPDX-License-Identifier: Apache-2.0
// Observe transfers at the native32 ports independently of the parser cursor.
// Count twelve data transfers exactly. Thirteen also represents any excess.
wire f_meta4 = meta4_valid && meta4_ready;
wire f_meta6 = meta6_valid && meta6_ready;
wire f_meta = f_meta4 || f_meta6;
wire f_word4 = req4_valid && req4_ready;
wire f_word6 = req6_valid && req6_ready;
wire f_word = f_word4 || f_word6;
wire [37:0] f_input = f_word6 ? req6_data : req4_data;
wire f_final = f_word && f_input[1];
wire f_good = f_input[5:2] == 4'hf && !f_input[0];
reg [3:0] f_count = 0;
reg f_after_last = 0;
reg f_bad = 0, f_receiving = 0, f_is6 = 0, f_ended = 0;

always @(posedge clk_net) begin
    f_after_last <= !rst_net && f_final;
    if (rst_net || f_meta) begin
        f_count <= 0;
        f_bad <= 0;
        f_receiving <= !rst_net;
        f_is6 <= !rst_net && f_meta6;
        f_ended <= 0;
    end else if (f_word) begin
        if (f_count < 13) f_count <= f_count + 1;
        f_bad <= f_bad || !f_good;
        f_receiving <= !f_final;
        f_ended <= f_final;
    end
    if (!rst_net) begin
        assert (!(f_meta4 && f_meta6) && !(f_word4 && f_word6));
        assert (f_meta == take_m && f_word == take && f_final == rx_end);
        assert (f_receiving == is_recv && f_is6 == sel6);
        assert (!f_word || (f_receiving && f_is6 == f_word6));
        assert (f_bad == bad_word && f_count <= 13);
        assert (f_bad || (f_count == 13 ? pos >= 52 && pos <= 68 : pos == 4*f_count));
        // A short request cannot reach the end of a signed frame.
        if (f_count < 13)
            assert ((auth_len == 0 && auth_pos == 0) || (auth_len >= 68 && auth_pos == 4*f_count));
        if (f_after_last)
            assert ((is_wait && !signed_w) == (!f_bad && f_count == 12));
        if (f_final)
            assert (plain == (f_count == 11 && !f_bad && f_good));
        assert (!is_recv || !signed_w);
        if (!is_idle && !is_recv && !signed_w)
            assert (f_ended && !f_bad && f_count == 12 && (is_wait || is_meta || is_out));
        if ((reply_meta_valid || reply_valid) && !signed_w)
            assert (f_ended && !f_bad && f_count == 12 && length == 48 &&
                    (!reply_meta_valid || reply_meta_data[15:0] == 48));
    end
end

endmodule
