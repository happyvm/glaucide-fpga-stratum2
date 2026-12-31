// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) begin
  if (!rst_net) begin
    assert (control == (r0_valid && r0_ready));
    assert (!control || (req_valid && req_ready && !reserve));
    cover (control && r1_valid);
    cover (r0_valid && !req_ready && !f_open && !reserve && !control);
  end
end
