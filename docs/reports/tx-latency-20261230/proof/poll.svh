// SPDX-License-Identifier: Apache-2.0
// A poll notification belongs to an accepted client descriptor only.
always @(posedge clk_net) begin
  if (!rst_net) begin
    assert (poll == ((r1_ready && r1_valid) ?
            (r1_data[15:0] == 68 ? 8'd192 : 8'd64) : 0));
    assert (poll == 0 || poll == 64 || poll == 192);
    assert (!reserve || poll == 0);
    cover (r1_data[15:0] == 48 && poll == 64);
    cover (r1_data[15:0] == 68 && poll == 192);
    cover (r1_valid && !req_ready && !f_open && !reserve && poll == 0);
  end
end
