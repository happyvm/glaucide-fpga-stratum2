// SPDX-License-Identifier: Apache-2.0
// Observe every accepted correction. The sampled time and epochs may jump
// arbitrarily on every SYNC edge, even when a leap notice is in flight.
reg seen_proc=0, seen_jump=0, corrected=0;
reg [15:0] tag=0;
reg [2:0] changes=0;
always @(posedge clk_sync)
  if (rst_sync) begin
    seen_proc<=0; seen_jump<=0; corrected<=0; tag<=0; changes<=0;
  end else begin
    seen_proc<=seen_proc || proc;
    seen_jump<=seen_jump || do_step;
    changes<={changes[1:0],changed};
    if (invalidate || do_step) corrected<=0;
    if (proc) begin corrected<=1; tag<=epoch; end
    assert((st!=0)==(seen_proc || seen_jump));
    assert(st!=0 || !small_spike);
    assert(!step_en || (seen_jump && !seen_proc && step_wait));
    assert(!seen_jump || seen_proc || need_correction);
    assert(!do_step || (!seen_proc && !seen_jump && !synced));
    assert(!proc || (ev && sel_data[492] && sel_data[508:493]==epoch
                         && !stale && !pending_leap && !epoch[15]));
    assert(!proc || !step_wait || epoch!=step_epoch);
    assert(!seen_proc || corrected || need_correction);
    assert(!corrected || (seen_proc && observed_epoch==tag));
    assert(!synced || (corrected && tag==epoch && !leaps_valid && !epoch[15]));
    assert(leaps_ready==leaps_valid);
    cover(step_en);
    cover(seen_jump && seen_proc && synced);
    cover(changes[1:0]==3 && synced);
  end
endmodule
