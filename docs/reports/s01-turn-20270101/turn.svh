// SPDX-License-Identifier: Apache-2.0
// Events at the external interface. Keep a permit only for an unserved
// offer that was actually present when the reservation was lifted.
reg entitlement = 0, consumed = 0, saw_busy = 0;
reg [2:0] skipped = 0;
wire admitted = @VALID && @READY;
wire eligible = @VALID && (!reserve || entitlement);
wire slot = !st && @ROOM;
always @(posedge clk_net) begin
  if (rst_net) begin
    entitlement <= 0;
    consumed <= 0;
    skipped <= 0;
    saw_busy <= 0;
  end else begin
    assert (deferred == entitlement);
    assert (q0 == eligible);
    assert (@GRANT == admitted);
    assert (!admitted || (eligible && slot && @OUT));
    assert (!reserve || !consumed || !admitted);
    assert (!eligible || !slot || @OUT);
    assert (!(eligible && slot && !@OTHERS) || admitted);
    assert (skipped < @N);
    if (eligible && slot && skipped == @LAST) assert (admitted);
    // Loss of valid also cancels the permit, even with no ready.
    entitlement <= @VALID && !@READY && (!reserve || entitlement);
    consumed <= admitted || (reserve && consumed);
    if (!eligible || admitted) skipped <= 0;
    else if (slot) skipped <= skipped+1;
    saw_busy <= !reserve && @VALID && !slot;
    cover (saw_busy && reserve && admitted);
    cover (reserve && consumed && @VALID && slot && !admitted);
    cover (reserve && admitted && skipped == @LAST);
    cover (reserve && entitlement && !@VALID);
  end
end
endmodule
