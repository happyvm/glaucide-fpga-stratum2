// SPDX-License-Identifier: Apache-2.0
// Local observer in a proof copy of the fast counter. A capture can occur
// on any non-exhausted snapshot. There is no bound on its retention.
(* anyseq *) wire capture;
reg tracking = 0, changed = 0;
reg [14:0] held_tag = 0;
wire [14:0] next_tag = snapshot[14:0];
wire exhausted = snapshot[15];
reg [3:0] history = 0;
always @(posedge clk) begin
`ifndef NEAR_LIMIT
  if ($initstate) assert (epoch == 0);
`endif
  if (!$initstate) begin
    if ($past(rst)) assert (epoch == 0);
    else assert (epoch == $past(snapshot[15:0]));
  end
  if (rst) begin
    tracking <= 0;
    changed <= 0;
    history <= 0;
  end else begin
    assert (snapshot[95:16] == time_rw[95:16]);
    assert (next_tag == epoch[14:0] + {14'b0, stepped});
    assert (exhausted == (epoch[15] || (stepped && &epoch[14:0])));
    if (tracking && !exhausted) begin
      if (changed || stepped) assert (next_tag > held_tag);
      else assert (next_tag == held_tag);
    end
    if (capture && !exhausted) begin
      held_tag <= next_tag;
      tracking <= 1;
      changed <= 0;
    end else if (stepped) changed <= 1;
    history <= {history[2:0], stepped};
`ifdef NEAR_LIMIT
    // Cover only. Release the DUT register's power-up value to shorten
    // witnesses near the two carry boundaries. The reset remains intact.
    cover (tracking && held_tag == 15'h7fff && stepped && snapshot[15:0] == 16'h8000);
    cover (epoch == 16'hffff && stepped && snapshot[15:0] == 16'h8000);
    cover (!$initstate && $past(epoch[15] && rst) && snapshot[15:0] == 0);
`else
    cover (tracking && held_tag == 1 && &history[2:0] && stepped && snapshot[15:0] == 5);
    cover (tracking && held_tag == 1 && !history[0] && stepped && snapshot[15:0] == 5);
`endif
  end
end
