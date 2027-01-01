// SPDX-License-Identifier: Apache-2.0
// Until the consumer takes a header, at most two words for that frame
// can have left its source. Neither producer can finish in two words.
wire [2:0] depth=3'd0 + h@H_rx_valid + !h@H_tx_ready + a@Fr_rx_valid + !a@Fr_tx_ready;
wire slot=!arb@F_st && a@Fr_tx_ready;
// When a previous frame is still selected, only the word behind
// its final marker (if any) can belong to the newly queued frame.
wire [1:0] ip_words=selected ? (!p@H_tx_ready && p@H_rx_data[1])
    : (2'd0 + p@H_rx_valid + !p@H_tx_ready);
wire [1:0] udp_words=ip_udp ? (!ut@Fp_tx_ready && ut@Fp_rx_data[1])
    : (2'd0 + ut@Fp_rx_valid + !ut@Fp_tx_ready);
reg skipped=0;
always @(posedge clk_net) begin
  if (rst_net) skipped<=0;
  else begin
    if (!p@H_tx_ready && p@H_rx_data[1] && !p@H_tail[1]) assert (ip_open);
    if (!ut@Fp_tx_ready && ut@Fp_rx_data[1] && !ut@Fp_tail[1]) assert (udp_out);
    if (!selected && !h@H_rx_valid) assert (!p@H_rx_valid);
    if (!ip_udp && !ut@Fr_rx_valid) assert (!ut@Fp_rx_valid);
    assert (h@H_tx_ready && depth<=3);
    if (h@H_rx_valid) assert (ipv@F_tx_st==1 && ipv@F_tx_cnt==ip_words*4);
    assert (ut@Fr_tx_ready);
    if (ut@Fr_rx_valid) assert (udp_out && udp@F_tx_oc==udp_words*4);
    assert (!ut@Fr_rx_ready || (ut@Fr_rx_valid && slot && a@Fr_tx_valid));
    assert (!ut@Fr_rx_valid || !slot || a@Fr_tx_valid);
    if (ut@Fr_rx_valid && slot && skipped) assert (ut@Fr_rx_ready);
    if (skipped) assert (!arb@F_rr);
    skipped<=ut@Fr_rx_valid && !ut@Fr_rx_ready && (slot || skipped);
    if (udp_out && !ut@Fr_rx_valid) assert (ip_udp);
    if (udp@F_tx_st==2) assert (ut@Fr_tx_valid);
    cover (ut@Fr_rx_valid && !ut@Fp_tx_ready && !slot);
    cover (skipped && ut@Fr_rx_valid);
  end
end
endmodule
