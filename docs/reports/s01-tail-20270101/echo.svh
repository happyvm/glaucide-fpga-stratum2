// SPDX-License-Identifier: Apache-2.0
// When returning the body, even the last word has no combinational dependency
// on a new descriptor or another RX transfer.
always @(posedge clk_net) begin
    assert (!reply || active);
    if (reply) begin
        assert (payload_ready == (payload_valid && out_payload_ready));
        assert (out_payload_valid == payload_ready);
        assert (!req_valid);
        if (payload_ready) assert (out_payload_data[5:1] == payload_data[5:1]);
    end
    if (req_valid) assert (payload_ready && out_payload_valid && !payload_data[1]);
    cover (reply && payload_valid && payload_data[1] && !out_payload_ready);
    cover (reply && payload_ready && payload_data[1]);
end
endmodule
