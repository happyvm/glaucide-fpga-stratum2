// SPDX-License-Identifier: Apache-2.0
module miter(
    input clk_net, input rst_net, input rst,
    input [37:0] inp_data, input inp_valid, input out_ready,
    input compare_t3, input real_time
);
    wire [86:0] state_a, state_b;
    wire [37:0] normal, tagged_word;
    wire [15:0] length_a, length_b;
    wire valid_a, valid_b, ready_a, ready_b, end_a, end_b;
    arty_top_core_eth_tx_fcs unmarked(
        rst_net, clk_net, rst, inp_data, inp_valid, ready_a,
        1'b0, 1'b0, normal, valid_a, out_ready, length_a, end_a, state_a
    );
    arty_top_core_eth_tx_fcs marked(
        rst_net, clk_net, rst, inp_data, inp_valid, ready_b,
        compare_t3, real_time, tagged_word, valid_b, out_ready, length_b, end_b, state_b
    );
    wire eligible = valid_a && normal[5:0] == 6'b110010;
    wire tag = eligible && compare_t3 && real_time;
    always @* begin
        assert(state_a == state_b);
        assert(ready_a == ready_b);
        assert(valid_a == valid_b);
        assert(length_a == length_b);
        assert(end_a == end_b);
        assert(!eligible || !normal[6]);
        assert((normal ^ tagged_word) == (tag ? 38'h40 : 38'b0));
        if (eligible) assert(tagged_word[6] == tag);
        cover(tag);
        cover(eligible && compare_t3 && !real_time);
        cover(eligible && !compare_t3 && real_time);
        cover(valid_a && normal[1:0] == 3 && compare_t3 && real_time);
        cover(valid_a && normal[5:0] == 6'b111110 && compare_t3 && real_time);
    end
    // Only the SMT witnesses and mutants use this stimulus. The
    // unbounded SAT check explicitly removes every assumption.
    reg [4:0] step = 0;
    always @(posedge clk_net) step <= step + 1;
    always @* begin
        assume(!rst && !rst_net && out_ready && inp_valid);
        assume(inp_data[37:6] == 0);
        if (step == 15)
            assume(inp_data[1] && (inp_data[5:2] == 12 || inp_data[5:2] == 15));
        else
            assume(inp_data[5:0] == 6'b111100);
    end
endmodule
