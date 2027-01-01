// SPDX-License-Identifier: Apache-2.0
// From input metadata to the end of the response, a lock interruption
// invalidates both kinds of access, even if the decision sees lock again.
reg interrupted=0;
always @(posedge clk_net) begin
  if (rst_net) interrupted<=0;
  else begin
    if (take_m) interrupted<=!sync || clock_step || wrong_epoch;
    else if (!sync || clock_step) interrupted<=1;
    assert(!interrupted || !xl_clock_ok);
    if (interrupted || !sync || clock_step) assert(!save_ctx && !consume);
  end
end
