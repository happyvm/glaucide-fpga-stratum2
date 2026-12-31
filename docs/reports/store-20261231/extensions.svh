// SPDX-License-Identifier: Apache-2.0
// Local transition relation. Length is expressed in bytes, including the header.
`ifdef CLIENT
wire f_use_mac = cmac;
wire f_accept_word = take_b;
wire [3:0] f_mask = rep_data[5:2];
wire [15:0] f_advertised = meta_data[143:128];
wire [10:0] f_cursor = cmac_rx_pos, f_limit = cmac_rx_len, f_boundary = cmac_data_len;
`else
`ifdef MIXED
wire f_use_mac = 1;
`else
wire f_use_mac = 0;
`endif
wire f_accept_word = take;
wire [3:0] f_mask = keep;
wire [15:0] f_advertised = n_len;
wire [10:0] f_cursor = auth_pos, f_limit = auth_len, f_boundary = covered_len;
`endif
wire f_legal_size = f_advertised >= 68 && f_advertised <= 1518 && f_advertised % 4 == 0;
wire [15:0] f_bytes_left = {ext_left,2'b00};
wire f_field = f_bytes_left == 0;
wire [15:0] f_size = data[15:0];
wire [15:0] f_rest = (f_field ? f_size : f_bytes_left) - 16'd4;
wire f_short_field = f_field ? f_size < 28 : ext_short;
wire f_malformed = ext_bad || f_mask != 15 || (f_field && (f_size % 4 != 0 || f_size < 16));
wire f_plain_end = !f_malformed && !f_short_field && f_rest == 0;
wire f_forbidden = f_use_mac && f_field && data[31:16] == 16'h2005;
wire f_consume = f_use_mac && f_accept_word && f_cursor < f_limit;
wire f_in_body = f_consume && f_cursor < f_boundary;
wire f_parse_word = pos >= 48 && (f_use_mac ? f_in_body : f_accept_word);
wire [6:0] f_bytes_received = pos + count;
wire [6:0] f_cap = f_use_mac ? 68 : 48;
reg [13:0] f_left_next;
reg f_short_next, f_bad_next;
reg [10:0] f_cursor_next, f_limit_next, f_boundary_next;
reg [6:0] f_pos_next;
always @(posedge clk_net) begin
    if (rst_net || take_m) begin
        f_left_next <= 0;
        f_short_next <= 0;
        f_bad_next <= 0;
        f_cursor_next <= 0;
        f_limit_next <= !rst_net && f_legal_size ? f_advertised[10:0] : 0;
        f_boundary_next <= rst_net ? 0 : f_advertised[10:0]-11'd20;
        f_pos_next <= 0;
    end else begin
        f_left_next <= f_parse_word ? f_rest[15:2] : ext_left;
        f_short_next <= f_parse_word && !f_use_mac ? f_short_field : ext_short;
        f_bad_next <= f_parse_word ? f_malformed || f_forbidden : ext_bad;
        f_cursor_next <= f_consume ? f_cursor+11'd4 : f_cursor;
        f_limit_next <= f_limit;
        f_boundary_next <= f_boundary;
        f_pos_next <= f_accept_word && pos < f_cap ? (f_bytes_received > f_cap ? f_cap : f_bytes_received) : pos;
    end
end
(* keep *) wire checked =
    ext_left == f_left_next && ext_short == f_short_next && ext_bad == f_bad_next &&
    f_cursor == f_cursor_next && f_limit == f_limit_next && f_boundary == f_boundary_next && pos == f_pos_next &&
    auth_meta_ok == f_legal_size && auth_take == f_consume && covered_take == f_in_body &&
    extension == (pos >= 48) && ext_bad_w == f_malformed &&
    ext_short_w == f_short_field && ext_left_w == f_rest[15:2] &&
`ifdef CLIENT
    plain_length == (pos >= 48 ? f_plain_end : f_bytes_received == 48) &&
    (!auth_length || (!ext_bad && f_bytes_left == 0 && f_cursor < f_limit && f_cursor+11'd4 == f_limit));
`else
    plain == (!f_use_mac || (f_mask == 15 && !err && !bad_word && pos == 44)) &&
    rx_valid == (ok0 && f_bytes_received >= 48 && !err && (f_use_mac || pos < 48 || f_plain_end)) &&
    (!start_verify || (!ext_bad && f_bytes_left == 0 && f_consume && f_cursor+11'd4 == f_limit));
`endif
endmodule
