// SPDX-License-Identifier: Apache-2.0
reg [3:0] left=0;
always @(posedge clk_net) begin
  assert (left<=7);
  assert (tx_st==(left!=0));
  assert (tx_cnt==(left ? 7-left : 0));
  assert (hdr_valid==(!left && (rep_pend || req_pend) && hdr_ready));
  assert (out_payload_valid==(left!=0 && out_payload_ready));
  if (out_payload_valid) assert (out_payload_data[5:0]=={4'hf,left==1,1'b0});
  if (rst_net) left<=0;
  else if (hdr_valid) left<=7;
  else if (out_payload_valid) left<=left-1'b1;
  cover (!rst_net && out_payload_valid && left==1);
end
endmodule
