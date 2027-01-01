// SPDX-License-Identifier: Apache-2.0
// Observe the raw input stream and track one transaction through the filter.
// The newest usable slot must refer to this insertion, even after a miss.
reg sample_seen=0;
reg [63:0] latest, received;
reg [1:0] slot;
wire [64:0] diff_signed={latest[63],latest}-{off0[63],off0};
wire [64:0] separation=diff_signed[64] ? -diff_signed : diff_signed;
wire [8:0] shifted_mask={1'b0,um}<<jj;
wire processing=s_div || s_sq0 || s_sq || finish;
always @(posedge clk_sync)
  if (rst_sync) sample_seen<=0;
  else begin
    if (take) begin
      sample_seen<=insert;
      latest<=samples_data[361:298];
      received<=samples_data[169:106];
      slot<=ep;
    end
    assert(st<=13);
    if (run) begin
      assert(cp==slot && reach[0]==sample_seen);
      if (sample_seen) assert(tnow==received && m_off[{cp,hd}]==latest);
      assert(r<=8);
      if (ageing) begin
        assert(jj<=8 && r==0 && !latest_ok);
        assert(s_age || jj<8);
        if (!sample_seen) begin
          assert(!shifted_mask[8]);
          assert(jj!=0 || (s_age && !rm[0]));
        end
      end
      if (post) assert(!um[0] || sample_seen);
      if (s_scan) begin
        assert(r<8 && jj<8 && cm!=0 && cm==(cand>>jj));
        assert(!found || bj!=0 || um[0]);
        assert(!found || bj<jj);
      end
      if (s_pick) assert(r<8 && (bj!=0 || um[0]));
      if (latest_ok) begin
        assert(post && um[0] && sample_seen && r>0);
        assert(separation<=34359738);
        if ((processing && refresh) || s_out)
          assert(hv && p_roff[cp]==off0 && tlast==t40);
      end
      if (s_out && stats_data[485]) begin
        assert(stats_data[434] && sample_seen);
        assert(stats_data[484:453]==received[63:32]);
        assert(stats_data[433:370]==off0 && separation<=34359738);
      end
    end
  end
endmodule
