// SPDX-License-Identifier: Apache-2.0
// Bind E1's word counter and P02's header shifter to THIS decision. No
// assumptions on time, epoch, backpressure, lock, input data or acknowledgments.
reg flight=0, flight_kod=0, flight_locked=0, lock_lost=0, by_previous=0;
reg [15:0] decision_status;
reg [63:0] decision_rx, decision_tx, actual_tx;
always @(posedge clk_net) begin
  if (rst_net) begin
    flight<=0;
    lock_lost<=0;
  end else begin
    if (done && go) begin
      flight<=1;
      flight_kod<=go_k;
      flight_locked<=sync;
      lock_lost<=!sync;
      by_previous<=xl_reply;
      decision_status<=n_ra[127:112];
      decision_rx<=m_rxts;
      decision_tx<=previous_tx;
    end else if (cancel_m || (send_o && o_last)) begin
      flight<=0;
    end else if (!sync) lock_lost<=1;

    if (send_o && at40) actual_tx<=t3;

    assert(flight==(is_meta || active_r));
    assert(!consume || (done && go_n && sync && !stale));
    if (flight) begin
      assert(flight_kod==kod && by_previous==xl_used);
      assert(m_ra[127:112]==decision_status);
      assert(flight_locked || lock_lost);
      assert(!lock_lost || !xl_clock_ok);
      if (flight_kod || !flight_locked) begin
        assert(decision_status[15:14]==3);
        assert(decision_status[7:0]==(flight_kod ? 0 : 16));
        assert(!by_previous);
      end
      if (!flight_kod) assert(m_rc==decision_rx && m_rxts==decision_rx);
      if (by_previous) assert(xl_t3==decision_tx && t3==decision_tx);
      if (active_r && accepted40) begin
        assert(m_t3==actual_tx);
        if (!flight_kod && by_previous) assert(actual_tx==decision_tx);
        if (!flight_kod && !by_previous) assert(actual_tx!=decision_rx && actual_tx!=0);
      end
    end

    if (is_meta && clock_step) assert(cancel_m && !send_m);
    if (save_ctx) assert(flight && !flight_kod && !lock_lost && flight_locked);
    assert(reply_valid==send_o);
    if (reply_valid) begin
      assert(flight && reply_data[0]==abort);
      if (k==0) assert(reply_data[37:22]==decision_status);
      if (!flight_kod && k==32) assert(reply_data[37:6]==decision_rx[63:32]);
      if (!flight_kod && k==36) assert(reply_data[37:6]==decision_rx[31:0]);
      if (k==40) assert(reply_data[37:6]==t3[63:32]);
      if (k==44) assert(accepted40 && reply_data[37:6]==actual_tx[31:0]);
      if (o_last && !abort) begin
        if (!flight_kod && by_previous) assert(actual_tx==decision_tx);
        if (!flight_kod && !by_previous) assert(actual_tx!=decision_rx && actual_tx!=0);
      end
    end
  end
end
