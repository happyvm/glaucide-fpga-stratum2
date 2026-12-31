// SPDX-License-Identifier: Apache-2.0
// Header acceptance fixes the remaining byte budget. The last beat
// waits for the checksum verdict and is not included in m_sent.
wire [15:0] held_size = {15'b0,held_keep[3]} + held_keep[2] + held_keep[1] + held_keep[0];
always @(posedge clk) begin
    cover (!rst && verdict && !bad && left == 1);
    cover (!rst && verdict && bad);
    if (!rst && st >= 3 && st <= 6) begin
        assert (len > 8 && len <= 1518);
        assert (left > 0 && left <= len - 8);
        if (st < 5) assert (left == len - 8);
        else begin
            assert ({1'b0,m_sent} + left == len - 8);
            assert (m_sent[1:0] == 0);
        end
        if (st == 6 && !held_err) assert (held_size == left);
    end
end
