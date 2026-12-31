// SPDX-License-Identifier: Apache-2.0
// Observe any word of the real 32 x 32 store, including a partial last
// word and any drain following a full store. No restriction on stalls.
(* anyconst *) reg [4:0] which;
wire [7:0] offset = {1'b0,which,2'b00};
wire [31:0] mask = {{8{payload_data[5]}},{8{payload_data[4]}},
                    {8{payload_data[3]}},{8{payload_data[2]}}};
reg captured = 0;
reg [31:0] expected;
wire [7:0] bytes_left = n + 8 - oc;
wire [3:0] lanes = bytes_left >= 4 ? 15 : bytes_left == 3 ? 14 : bytes_left == 2 ? 12 : 8;
wire final_word = bytes_left <= 4;
wire [7:0] body_words = (n+3)>>2;
wire [7:0] pending = 2 + body_words;
wire [7:0] rank = st == 4 ? pending + 4 : st == 5 ? pending + 3 :
                  st == 6 ? pending + 2 : is_req ? pending + 1 :
                  is_out ? pending - (oc>>2) : 0;
wire service = st >= 4 || (is_req && ip_req_ready) || (is_out && ip_payload_ready);
reg [7:0] next_rank;
reg track = 0;
always @(posedge clk_net) begin
    if (rst_net || take_r) captured <= 0;
    else if (take_p && n == offset) begin
        captured <= 1;
        expected <= payload_data[37:6] & mask;
    end
    track <= !rst_net && st >= 2;
    next_rank <= rank - service;
    if (!rst_net) begin
        assert (st != 7 && (!is_coll || n[1:0] == 0));
        assert (st < 2 || (n > 0 && rank >= 1 && rank <= 38));
        assert (!track || (rank == next_rank && (next_rank != 0 || is_idle)));
        assert (captured == (offset < n));
        if (captured) assert (mem[which] == expected);
        if (is_req) assert (checksum != 0);
        assert (ip_req_valid == (is_req && ip_req_ready));
        assert (ip_payload_valid == (is_out && ip_payload_ready));
        if (ip_payload_valid) begin
            assert (ip_payload_data[5:0] == {lanes,final_word,final_word && abort});
            if (oc == offset + 8)
                assert (captured && ip_payload_data[37:6] == expected);
        end
        cover (is_out && oc == offset + 8 && ip_payload_valid && lanes == 14 && !abort);
        cover (is_out && oc == offset + 8 && !ip_payload_ready && which > 0);
    end
end
endmodule
