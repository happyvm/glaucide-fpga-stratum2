// SPDX-License-Identifier: Apache-2.0
// Observe accepted bytes, then follow any one descriptor slot through wrap.
// All blocked, retired and TX toggle inputs are unrestricted.
(* anyconst *) reg [5:0] f_slot;
reg [7:0] f_off = 0;
reg f_ipv6 = 0, f_len = 0, f_hop = 0, f_type = 0;
reg [6:0] f_depth = 0;
reg [5:0] f_pop = 0;
reg f_sound = 1, f_tag = 0, f_valid = 0;
reg [2:0] f_sync = 0;
wire f_edge = f_sync[2] ^ f_sync[1];
wire [5:0] f_push = f_pop + f_depth[5:0];
wire [5:0] f_distance = f_slot - f_pop;
wire f_finish = frames_data[1];
wire f_abort = frames_valid && f_finish && frames_data[0];
wire f_word = frames_valid && !f_blocked && !f_abort && !(f_finish && f_depth == 64);
wire f_commit = f_word && f_finish;
wire [15:0] f_first = frames_data[37:22];
wire [15:0] f_second = frames_data[21:6];
wire f_header = f_ipv6 && f_len && f_hop;
wire f_class = f_header && f_type && f_off == 88 && frames_data[5:2] == 12;
wire f_retire = f_ok || f_bad;
always @(posedge clk) begin
  f_valid <= 1;
  if (rst) begin
    f_sync <= 0;
    f_sound <= 1;
    f_depth <= 0;
    f_pop <= 0;
  end else begin
    f_sync <= {f_sync[1:0],f_src};
    // A retirement from an empty FIFO violates the consumer contract.
    if (f_retire && f_depth == 0) f_sound <= 0;
    f_depth <= f_depth + f_commit - f_retire;
    if (f_retire) f_pop <= f_pop + 1;
    if (f_commit && f_push == f_slot) f_tag <= f_class;
  end
  if (rst || f_abort || f_commit) begin
    f_ipv6 <= 0;
    f_len <= 0;
    f_hop <= 0;
    f_type <= 0;
    f_off <= 0;
  end else if (f_word) begin
    if (f_off < 116) f_off <= f_off + 4;
    if (f_off == 12) f_ipv6 <= f_first == 16'h86dd;
    if (f_off == 16) f_len <= f_second == 32;
    if (f_off == 20) f_hop <= f_first == 16'h3aff;
    if (f_off == 52) f_type <= f_second == 16'h8700;
  end

  assert (f_sync == {sf3,sf2,sf1});
  assert (sfd_e == f_edge);
  assert (nd_sfd == nd_toggle);
  if (f_valid) assert (nd_sfd == $past(!rst && (nd_sfd ^ nd_start)));
  if (!f_edge) assert (!nd_start);
  if (f_sound) begin
    assert (f_depth <= 64 && depth == f_depth);
    assert (cookie_rd[5:0] == f_pop && cookie_wr[5:0] == f_push);
    assert (commit == f_commit && rewind == f_abort && wr == f_word);
    assert (frames_ready == (f_word || f_abort));
    assert (f_off == {1'b0,word_pos,2'b00} && f_off <= 116);
    assert (ip6 == f_ipv6);
    assert (nd_header == (f_ipv6 && f_len && (f_off == 20 || f_hop)));
    assert (nd_type == (f_header && f_type));
    if (f_off <= 12) assert (!f_ipv6);
    if (f_off <= 16) assert (!f_len);
    if (f_off <= 20) assert (!f_hop);
    if (f_off <= 52) assert (!f_type);
    if (f_commit) assert (nd_frame == f_class);
    if (f_distance < f_depth) assert (solicitations[f_slot] == f_tag);
    if (f_depth == 0) assert (!nd_start);
    if (f_pop == f_slot && f_depth != 0) begin
      assert (nd_head == f_tag);
      assert (nd_start == (f_edge && f_tag));
    end
  end
  // @COVERS@
end
endmodule
