  // SPDX-License-Identifier: Apache-2.0
  // Local NET proof. Count admissions to META, independently of TX readiness.
  localparam [22:0] F_LIMIT = 23'd5000000;
  localparam [22:0] F_RELOAD = F_LIMIT - 1'b1;
  reg [22:0] f_elapsed = F_LIMIT;
  reg f_waiting = 0;
  reg f_past = 0;
  wire [198:0] f_item = {header, mac, pointer, param, tx_checksum};
  wire [3:0] f_addr = tx_index[3:0] - 4'd7;
  always @(posedge clk_net) begin
    f_past <= 1;
    // Independent saturating count from the most recent admission.
    if (rst_net) begin
      f_elapsed <= F_LIMIT;
      f_waiting <= 0;
    end else begin
      if (verified)
        f_elapsed <= 1;
      else if (f_elapsed < F_LIMIT)
        f_elapsed <= f_elapsed + 1'b1;
      f_waiting <= verified || (f_waiting && !send_m);
    end
    assert (f_elapsed <= F_LIMIT);
    assert (cooldown == F_LIMIT - f_elapsed);
    assert (!verified || f_elapsed == F_LIMIT);
    assert (free == (tx_st == 0 && f_elapsed == F_LIMIT));
    // At expiry an idle transmitter can collect a new option-free packet.
    if (free && observe[40] && !observe[41] && observe[45:42] == 0)
      assert (start);
    assert (pending == f_waiting);
    assert (cooldown <= F_RELOAD);
    assert (!active || (cooldown == 0 && tx_st == 0));
    assert (!verifying || cooldown == 0);
    assert (!verified || cooldown == 0);
    assert (!(start || take || save_opt) || (tx_st == 0 && cooldown == 0));
    assert (!pending || tx_index == 0);
    assert (!sending || !control_active);
    assert (!sending || tx_index <= {1'b0, ihl} + 5'd3);
    assert (!sending || tx_index < 7 || quote_q == quote[f_addr]);
    assert (!pending || !control_meta_valid || !grant || send_m != last_error);
    assert (!send_m || (pending && icmp_meta_valid && icmp_meta_ready));
    assert (!sending || (icmp_data_valid == icmp_data_ready && !icmp_meta_valid));
    if (!f_past || $past(rst_net)) begin
      assert (cooldown == 0 && tx_st == 0);
    end else begin
      if ($past(verified)) begin
        assert (cooldown == F_RELOAD);
        assert (pending);
      end else begin
        if ($past(cooldown) != 0)
          assert (cooldown == $past(cooldown) - 1'b1);
        else
          assert (cooldown == 0);
        assert (!pending || $past(pending));
      end
      if ($past(pending && !send_m))
        assert (pending);
      if ($past(send_m))
        assert (sending && tx_index == 0);
      if (sending && !$past(sending))
        assert ($past(send_m));
      if ($past(pending || sending))
        assert (f_item == $past(f_item));
      if ($past(sending && !icmp_data_ready)) begin
        assert (sending && tx_index == $past(tx_index));
        // Word 6 uses a live configuration input; qualify only that word.
        if (tx_index != 6 || local_rw == $past(local_rw))
          assert (icmp_data_data == $past(icmp_data_data));
      end
      if ($past(sending && icmp_data_ready && !last))
        assert (sending && tx_index == $past(tx_index) + 1'b1);
      if ($past(sending && icmp_data_ready && last))
        assert (tx_st == 0);
      cover (pending && cooldown == F_RELOAD && param);
      cover (pending && cooldown == F_RELOAD && !param && udp);
      cover (pending && cooldown == F_RELOAD && !param && !udp);
      cover (send_m && $past(pending && !icmp_meta_ready));
      cover (sending && tx_index == 7 && icmp_data_ready && $past(sending && !icmp_data_ready));
      cover (tx_st == 0 && cooldown != 0 && $past(sending && last && icmp_data_ready));
    end
  end
