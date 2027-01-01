// SPDX-License-Identifier: Apache-2.0
// Unrestricted epoch, leap and selection inputs. The command chain separately
// establishes when the issuing epoch ends in the actual controller.
reg seen_proc=0, seen_jump=0, corrected=0, previous_service=0;
reg [15:0] tag=0, issuing=0;
reg [31:0] previous_second=0;
reg [2:0] changes=0;
reg blocked=0, returned=0;
wire [31:0] advance=time_rw[95:64]-previous_second;
wire [63:0] magnitude=sel_data[489] ? -sel_data[489:426] : sel_data[489:426];
always @(posedge clk_sync)
  if (rst_sync) begin
    seen_proc<=0; seen_jump<=0; corrected<=0; previous_service<=0;
    tag<=0; changes<=0; blocked<=0; returned<=0;
  end else begin
    seen_proc<=seen_proc || proc;
    seen_jump<=seen_jump || do_step;
    changes<={changes[1:0],changed};
    if (invalidate || do_step) corrected<=0;
    if (proc) begin corrected<=1; tag<=epoch; end
    previous_service<=confirmed;
    if (confirmed) begin
        issuing<=epoch;
        previous_second<=time_rw[95:64];
        blocked<=1;
        returned<=0;
    end else if (blocked) begin
        if (epoch!=issuing) returned<=1;
        if (release_w) blocked<=0;
    end
    assert((st!=0)==(seen_proc || seen_jump));
    assert(st!=0 || !small_spike);
    assert(st!=0 || !panic_hold);
    assert(!armed_step || (st==2 && !small_spike && !panic_hold && !need_correction && !requalify));
    assert(!step_en || (seen_jump && step_wait && need_correction && !synced));
    assert(!step_en || previous_service==seen_proc);
    assert(!seen_jump || seen_proc || need_correction);
    assert(!do_step || (!synced && !proc && !panic_hold));
    assert(!do_step || confirmed || (!seen_proc && !seen_jump));
    assert(!confirmed || (corrected && tag==epoch && seen_proc && !blocked));
    assert(!proc || (ev && sel_data[492] && sel_data[508:493]==epoch
                         && !stale && !pending_leap && !epoch[15]));
    assert(!proc || !step_wait || epoch!=step_epoch);
    assert(!seen_proc || corrected || need_correction);
    assert(!corrected || (seen_proc && observed_epoch==tag));
    assert(!synced || (corrected && tag==epoch && !leaps_valid && !epoch[15]));
    assert(leaps_ready==leaps_valid);
    assert(blocked==requalify);
    assert(!blocked || (!synced && previous_second==witness_second));
    assert(!blocked || returned || (step_wait && step_epoch==issuing));
    assert(!release_w || (blocked && returned && proc && sel_data[542]
        && !invalidate && !advance[31] && advance!=0 && magnitude<=4294967));
    cover(step_en);
    cover(seen_jump && seen_proc && synced);
    cover(changes[1:0]==3 && synced);
  end
endmodule
