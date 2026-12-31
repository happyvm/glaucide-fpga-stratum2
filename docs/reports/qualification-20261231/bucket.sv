// SPDX-License-Identifier: Apache-2.0
// One arbitrary slot. Other addresses may return unrelated data at every read.
// Every unmodelled transition before the final decision is unconstrained.
module bucket(input clk_net, rst_net, valid_w, take_m, go, send_m, send_o, o_last,
              input [2:0] early_state, input [5:0] hs, input [31:0] combined_hi,
              input [95:0] time_rw, input [47:0] other);
    (* anyconst *) reg [11:0] address;
    reg [47:0] slot = 0;
    wire [15:0] rate_limit = 8;
    wire [15:0] cnt, cnt_n;
    wire [47:0] word_rd, word_n;
    wire [31:0] sec;
    wire same, unl, allowed, is_wait, done, combine;
    // GENERATED
    reg wrote = 0;
    reg [31:0] ref_sec = 0;
    reg [3:0] ref_count = 0;
    wire tracked = bix == address;
    wire [3:0] used = time_rw[95:64] == ref_sec ? ref_count : 0;
    always @(posedge clk_net) begin
        wrote <= !rst_net && done && valid_w && tracked;
        if (!rst_net && done && valid_w && tracked) begin
            ref_sec <= time_rw[95:64];
            ref_count <= used < 8 ? used + 1 : 8;
        end
        assert(slot == {ref_sec,12'b0,ref_count});
        assert(ref_count <= 8);
        assert(!wrote || !is_wait);
        assert(!hash_ready || bucket_ready);
        if (hash_ready && tracked && !wrote) assert(rlq == slot);
        if (done && tracked) begin
            assert(rlq == slot);
            assert(cnt == used);
            assert(allowed == (used < 8));
        end
        cover(!rst_net && done && valid_w && tracked && used == 8);
        cover(!rst_net && done && valid_w && tracked && ref_count == 8 &&
              ref_sec == 32'hffffffff && sec == 0 && allowed);
        cover(rst_net && wrote && ref_count == 8);
        cover(wrote && ref_count != 0 && slot != rlq);
    end
endmodule
