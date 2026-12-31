// SPDX-License-Identifier: Apache-2.0
// Bind inside arty_top_core_sync_engine_selection. No assumptions on
// the graph, IDs (even collisions), missing slots or the event contents.
  wire [3:0] present_now = {ok3,ok2,ok1,ok0};
  wire [3:0] votes_now = {el3,el2,el1,el0};
  wire [15:0] incoming_gen = stats_data[452:437];
  wire [1:0] incoming_idx = stats_data[436:435];
  wire [7:0] incoming_stratum = stats_data[169:162];
  wire [31:0] incoming_ref = stats_data[159:128];
  wire accepted = st == 0 && stats_valid && incoming_gen >= epoch;
  wire fresh = accepted && incoming_gen != epoch;
  wire usable = stats_data[434] && !incoming_gen[15] && |stats_data[177:170] &&
                incoming_stratum > 0 && incoming_stratum <= 15 && stats_data[161:160] != 3;
  wire [3:0] dependencies;
  wire [3:0] visible_refs = usable && incoming_stratum != 1 ? dependencies : 0;

  wire multisource = n_en > 1;
  `include "graph.vh"

  // On entry elapsed == 0. Check 16 consecutive DIST cycles, all
  // vote writes and their alignment. Later stages must preserve them.
  wire in_dist = st == 1;
  wire [3:0] elapsed = {ia, ph};
  wire [3:0] stage = elapsed == 0 ? 15 : elapsed == 1 ? paths1 :
                     elapsed == 2 ? paths2 : elapsed == 3 ? paths3 : forbidden;
  wire [3:0] next_stage = elapsed == 0 ? paths1 : elapsed == 1 ? paths2 :
                          elapsed == 2 ? paths3 : forbidden;
  wire invariant = pending_refs == stage;
  wire vote_base = present_now[ia] && !dependent && rd_sat < 33'h180000000;
  wire leaving = in_dist && elapsed == 15;
  wire [3:0] done = in_dist ? (4'b0001 << ia) - 1'b1 : 4'b1111;
  wire all_clear = !((!ok0 && |refs0) || (!ok1 && |refs1) ||
                     (!ok2 && |refs2) || (!ok3 && |refs3));
  wire legal = (in_dist ? invariant : forbidden == 0) &&
               !(|(votes_now & forbidden & done)) && all_clear;
  reg legal_before, multiple_before, was_reset;
  always @(posedge clk_sync) begin
    was_reset <= rst_sync;
    legal_before <= legal;
    multiple_before <= n_en > 1;
  end

  // Check all graph and validity writes, including holding other slots.
  reg check_rows;
  always @(posedge clk_sync) check_rows <= rst_sync || !leaving || invariant;
  reg [15:0] expected_epoch;
  reg [3:0] expected_valid;
  reg [3:0] expected_row [0:3];
  generate
    for (i = 0; i < 4; i = i+1) begin: shadow
      assign dependencies[i] = peer_ids[32*i+:32] == incoming_ref;
      always @(posedge clk_sync) begin
        if (rst_sync || (leaving && forbidden[i])) begin
          expected_valid[i] <= 0;
          expected_row[i] <= 0;
        end else if (accepted && incoming_idx == i) begin
          expected_valid[i] <= usable;
          expected_row[i] <= visible_refs;
        end else begin
          expected_valid[i] <= !fresh && present_now[i];
          expected_row[i] <= fresh ? 4'b0 : graph[i];
        end
      end
    end
  endgenerate

  reg expect_dist, expect_inter, was_aligned;
  reg [3:0] expect_time, expect_pending, expected_votes, check_votes;
  always @(posedge clk_sync) begin
    expected_epoch <= rst_sync ? 0 : (accepted ? incoming_gen : epoch);
    expect_dist <= !rst_sync && (accepted || (in_dist && elapsed != 15));
    expect_inter <= !rst_sync && in_dist && elapsed == 15;
    expect_time <= accepted ? 0 : elapsed + 1;
    expect_pending <= accepted ? 15 : next_stage;
    was_aligned <= accepted || invariant;
  end
  generate
    for (i = 0; i < 4; i = i+1) begin: vote
      wire writing = in_dist && elapsed == 4*i+3;
      always @(posedge clk_sync) begin
        expected_votes[i] <= !rst_sync && (writing ? vote_base && !forbidden[i] : votes_now[i]);
        check_votes[i] <= rst_sync || !writing || invariant;
      end
    end
  endgenerate

  (* keep *) wire checked_reset = legal && st == 0 && epoch == 0 && present_now == 0 &&
                  {refs3, refs2, refs1, refs0} == 0 && votes_now == 0;
  (* keep *) wire checked_rows = epoch == expected_epoch && (!check_rows || (expected_valid == present_now &&
                  expected_row[0] == refs0 && expected_row[1] == refs1 &&
                  expected_row[2] == refs2 && expected_row[3] == refs3));
  (* keep *) wire checked_schedule = in_dist == expect_dist && (!expect_dist || elapsed == expect_time)
                  && (!expect_inter || st == 2);
  (* keep *) wire checked_mask = !expect_dist || !was_aligned || pending_refs == expect_pending;
  (* keep *) wire checked_votes = !(|(check_votes & (expected_votes ^ votes_now)));
  (* keep *) wire checked_invariant = !legal_before || multiple_before != (n_en > 1) || legal;
  (* keep *) wire checked = checked_rows && checked_schedule && checked_mask &&
                            checked_votes && checked_invariant && (!was_reset || checked_reset) &&
                            stats_ready == (st == 0 && stats_valid);

  // Local witnesses, with unconstrained predecessor state. For the
  // requested vote, distance and old-system-peer tests already pass.
  wire [15:0] edges = {refs3, refs2, refs1, refs0};
  wire candidate = !rst_sync && in_dist && legal && n_en == 4 && vote_base;
  wire first_vote = candidate && elapsed == 3;
  reg chain, cycle, missing, alias_ok, purge;
  always @(posedge clk_sync) begin
    chain    <= first_vote && edges == 16'h0842 && present_now == 15;
    cycle    <= first_vote && edges == 16'h4842 && present_now == 15;
    missing  <= first_vote && edges == 16'h0842 && present_now == 7;
    alias_ok <= first_vote && edges == 16'h000a && present_now == 3;
    purge    <= candidate && leaving && edges == 16'h0112 && present_now == 15;
  end
  (* keep *) wire c_chain = chain && el0 && pending_refs == 0;
  (* keep *) wire c_cycle = cycle && !el0 && pending_refs == 15;
  (* keep *) wire c_missing = missing && !el0 && pending_refs == 7;
  (* keep *) wire c_alias = alias_ok && el0 && pending_refs == 0;
  (* keep *) wire c_purge = purge && st == 2 && present_now == 8 && votes_now == 8 && edges == 0;
