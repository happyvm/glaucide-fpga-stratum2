// SPDX-License-Identifier: Apache-2.0
`ifdef FORMAL
  always @(posedge clk) if (!rst) begin
    // A non-idle engine has already initialized the slot it processes.
    assert (st == 0 || initialized[cp]);
    // Carry the accepted timestamp relation through the arithmetic,
    // distinguishing a refresh from a new estimate at every stage.
    if (jit && !refresh && m_hv)
      assert (t40 != m_tl && (t40 - m_tl) < 64'h8000000000000000);
    // At most four successive strict decreases are possible. Rank only
    // advances by one, so even eight empty stages leave enough cycles.
    if (post) begin
      assert ((next_pending & ~pending_refs) == 0);
      if (pending_refs != next_pending)
        assert ({1'b0, r} + pending_refs[0] + pending_refs[1] +
                pending_refs[2] + pending_refs[3] <= 5'd4);
      if (st >= 8) assert (r == 8);
      // p_hv may rise on acceptance but then um was already nonzero.
      assert (present[cp] == will_have);
    end
    // The mask excludes retained RAM from before a reset or generation
    // change. An exhausted generation cannot shift a one into any row.
    if (epoch[15]) begin
      assert (!initialized[0] || p_reach[0] == 0);
      assert (!initialized[1] || p_reach[1] == 0);
      assert (!initialized[2] || p_reach[2] == 0);
      assert (!initialized[3] || p_reach[3] == 0);
    end
  end
`endif
