// SPDX-License-Identifier: Apache-2.0
// An unmuted MAC provides the reference wire timeline. The pin monitor
// counts reference nibbles, independent of mute control, len and state.
module compare(input clk_tx, rst_tx, rst, input [9:0] frames_data,
               input frames_valid, mute);
  wire [3:0] data, ref_data;
  wire en, ready, launch, mark, und, muted;
  wire ref_en, ref_ready, ref_launch, ref_mark, ref_und;
  wire [31:0] control, ref_control;
  mac_dut dut(
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(rst), .mute(mute),
    .frames_data(frames_data), .frames_valid(frames_valid), .frames_ready(ready),
    .txd(data), .tx_en(en), .sfd(launch), .underrun(und),
    .f_mark(mark), .f_control(control), .f_muted(muted)
  );
  mac_clean clean(
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(rst), .mute(1'b0),
    .frames_data(frames_data), .frames_valid(frames_valid), .frames_ready(ref_ready),
    .txd(ref_data), .tx_en(ref_en), .sfd(ref_launch), .underrun(ref_und),
    .f_mark(ref_mark), .f_control(ref_control)
  );

  // The current pins were loaded at the preceding edge. Age counts
  // enabled nibbles *before* that edge and saturates at 21. A mute sampled
  // while the high nibble of byte two is present (20) suppresses byte three.
  reg [4:0] age = 0;
  reg mute_q = 0, reset_q = 0, hidden_q = 0, mark_q = 0;
  wire cut = ref_en && age <= 20 && mute_q;
  wire hidden = ref_en && (hidden_q || cut);
  wire tail = ref_en && age == 21 && !hidden_q;
  wire done = ref_control[1];  // ended, whether normal or err
  reg seen_drop = 0, reset_drop = 0, protected_end = 0;
  always @(posedge clk_tx) begin
    // State, counters, input byte and flags, start/end/abort decisions.
    assert (control == ref_control);
    assert (ready == ref_ready);
    assert (launch == ref_launch);
    assert (mark == ref_mark);
    assert (und == ref_und);
    assert (mark == mark_q);
    assert (ref_mark == (ref_en && age == 15));
    assert (!ref_mark || ref_data == 4'hd);
    assert (!ref_en || age >= 15 || ref_data == 4'h5);

    // Every visible nibble is identical to the clean wire, except for
    // the suffix of a cancelled frame. No relaunch before the next start.
    assert ({en,data} == (hidden ? 5'b0 : {ref_en,ref_data}));
    if (ref_en) assert (muted == hidden);
    if (ref_en && hidden_q) assert (!en && data == 0);
    if (tail) assert (en && data == ref_data);
    if (ref_en && age == 0) assert (en == !mute_q);
    if (reset_q) assert (!en && !muted && data == 0 && !und && !mark && !launch);

    mute_q <= mute;
    reset_q <= rst_tx;
    mark_q <= launch && !rst_tx;
    hidden_q <= hidden && !rst_tx;
    if (rst_tx || !ref_en) age <= 0;
    else if (age < 21) age <= age + 1'b1;
    if (rst_tx) begin
      seen_drop <= 0;
      reset_drop <= hidden;
      protected_end <= 0;
    end else begin
      if (hidden && done) seen_drop <= 1;
      if (tail && done && mute) protected_end <= 1;
    end

    cover (cut && age == 0 && !en);
    cover (cut && age == 8 && !hidden_q);
    cover (cut && age == 15 && !hidden_q && mark && !en);
    cover (cut && age == 16 && !hidden_q);
    cover (cut && age == 17 && !hidden_q);
    cover (cut && age == 18 && !hidden_q);
    cover (cut && age == 19 && !hidden_q);
    cover (cut && age == 20 && !hidden_q);
    cover (tail && mute_q && en && age == 21);
    cover (hidden && !mute_q && age == 21 && done);
    cover (protected_end && cut && age == 0);
    cover (seen_drop && mark && en && data == 4'hd);
    cover (reset_drop && mark && en && data == 4'hd);
    cover (ref_und && hidden_q && !en);
  end
endmodule
