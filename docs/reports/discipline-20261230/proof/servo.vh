// SPDX-License-Identifier: Apache-2.0
// Bind to the actual tagged servo. No constraint on time, leaps or selection.
  wire boundary = time_rw[15] || time_rw[15:0] != observed_epoch || leaps_valid;
  wire waiting = (step_wait && time_rw[15:0] == step_epoch) ||
                 (leaps_valid && leaps_data == time_rw[15:0]);
  wire [31:0] signed_saved = staged_freq ^ 32'h80000000;
  wire [31:0] expected_rate = (leaps_valid && just_finished) ? staged_freq : freq;
  reg last_interrupt = 0, last_admit = 0, last_leap = 0, last_fin2 = 0;
  reg [31:0] before_rate = 0;
  reg [15:0] before_epoch = 0;
  always @(posedge clk_sync) begin
    last_interrupt <= !rst_sync && boundary && ph != 0;
    last_admit <= !rst_sync && (need_correction || boundary) && proc;
    last_leap <= !rst_sync && leaps_valid && time_rw[15:0] == leaps_data;
    last_fin2 <= !rst_sync && ph == 5 && !boundary;
    before_rate <= expected_rate;
    before_epoch <= time_rw[15:0];
    if (!rst_sync) begin
      assert (!small_spike || st == 3'd2);
      assert (!just_finished || (ph == 0 && !need_correction));
      assert ((ph == 0 || !need_correction) && (!step_wait || need_correction));
      if (ph == 5 || just_finished)
        assert (signed_saved >= 32'h7a80a008 && signed_saved <= 32'h857f5ff8);
      assert (leaps_ready == leaps_valid);
      if (boundary || need_correction) assert (!synced && trim == expected_rate);
      if (waiting || time_rw[15]) assert (!ev && !synced);
      if (last_leap) assert (step_wait && step_epoch == before_epoch);
      if (last_interrupt)
        assert (ph == 0 && !muv && need_correction && !step_en &&
                freq == before_rate && trim == before_rate);
      if (last_admit) assert (ph == 6 && mq == 0 && !need_correction);
      if (last_fin2 && leaps_valid) assert (trim == before_rate && !synced);
    end
  end
