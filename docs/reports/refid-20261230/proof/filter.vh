// SPDX-License-Identifier: Apache-2.0
// Bind inside arty_top_core_sync_engine_filter.
  wire [3:0] present_now = present;
  wire multisource = 1'b1;
  `include "graph.vh"

  // The number of completed ranks r is a lower bound on graph rounds.
  // Ageing uses the multiplier with mk=0. Jitter uses it with mk=1.
  wire before_graph = st == 1 || st == 3 || (st == 2 && !mk);
  wire computing = st != 0 && !before_graph;
  wire converged = pending_refs == forbidden;
  wire progressing = converged || (r < 4 && pending_refs == paths3) ||
                     (r < 3 && pending_refs == paths2) || (r < 2 && pending_refs == paths1) ||
                     (r == 0 && pending_refs == 15);
  wire legal = st <= 13 && (!before_graph || r == 0) && (st < 8 || r == 8) &&
               (!computing || progressing) && !(|(present & ~initialized)) &&
               (st != 0 ? initialized[cp] : forbidden == 0);

  wire incoming = st == 0 && samples_valid && samples_data[379:364] >= epoch;
  wire matching_loss = $bits(miss_data) == 2 ||
                       (!epoch[15] && (miss_data >> 2) == epoch);
  wire lost = st == 0 && !samples_valid && miss_valid && matching_loss;
  wire accepted = incoming || lost;
  wire [1:0] idx = incoming ? samples_data[363:362] : miss_data[1:0];
  wire [3:0] slot = 4'b0001 << idx;
  wire [7:0] level = samples_data[105:98];
  wire [31:0] reported = samples_data[95:64];
  wire secondary = level >= 2 && level <= 15;
  wire [3:0] dependencies;
  wire direct_loop = secondary && (reported == local_ids[31:0] || reported == local_ids[63:32] ||
                                   reported == local_ids[95:64] || dependencies[idx]);
  wire new_epoch = incoming && samples_data[379:364] != epoch;
  wire restart = new_epoch || !initialized[idx] ||
                 (incoming && (direct_loop || dependencies != graph[idx]));
  wire inserted = incoming && !direct_loop && !samples_data[379];
  wire transfer = st == 13 && stats_ready;
  wire [3:0] focus = 4'b0001 << cp;
  wire has_measurement = |p_reach[cp] && p_meta[cp][105:98] >= 1 && p_meta[cp][105:98] <= 15 &&
                         p_meta[cp][97:96] != 3 && (p_hv[cp] || |um);

  reg legal_before, was_reset, check_purge, check_restart, inserted_before;
  reg [1:0] prev_idx;
  reg [3:0] expected_rows [0:3];
  reg [3:0] expected_initialized, expected_present;
  generate
    for (i = 0; i < 4; i = i+1) begin: admission
      assign dependencies[i] = secondary && reported == peer_ids[32*i+:32];
      always @(posedge clk_sync)
        expected_rows[i] <= rst_sync ? 0 : (incoming && idx == i ? dependencies : graph[i]);
    end
  endgenerate
  always @(posedge clk_sync) begin
    legal_before <= legal;
    was_reset <= rst_sync;
    prev_idx <= idx;
    check_restart <= !rst_sync && accepted && restart;
    inserted_before <= inserted;
    check_purge <= rst_sync || !transfer || converged;
    if (rst_sync) begin
      expected_initialized <= 0;
      expected_present <= 0;
    end else if (transfer) begin
      expected_initialized <= initialized & ~forbidden;
      expected_present <= present & ~forbidden;
    end else begin
      expected_initialized <= new_epoch ? slot : (accepted ? initialized | slot : initialized);
      expected_present <= new_epoch ? 0 : (st == 1 && jj == 8 ?
                          ((present & ~focus) | (has_measurement ? focus : 0)) : present);
    end
  end
  (* keep *) wire checked_reset = legal && st == 0 && initialized == 0 && present == 0 &&
                  {refs3, refs2, refs1, refs0} == 0;
  (* keep *) wire checked_rows = expected_rows[0] == refs0 && expected_rows[1] == refs1 &&
                  expected_rows[2] == refs2 && expected_rows[3] == refs3;
  (* keep *) wire checked_purge = !check_purge || (expected_initialized == initialized &&
                                                   expected_present == present);
  (* keep *) wire checked_restart = !check_restart || (st == 1 && cp == prev_idx &&
                  !p_hv[prev_idx] && p_reach[prev_idx] == {7'b0, inserted_before} &&
                  rm == {7'b0, inserted_before});
  (* keep *) wire checked_invariant = !legal_before || legal;
  (* keep *) wire checked = checked_rows && checked_purge && checked_restart &&
                            checked_invariant && (!was_reset || checked_reset) &&
                            stats_valid == transfer;

  // Non-vacuity of key local transitions. The word already being emitted
  // is consumed by selection, which independently rejects the same graph.
  reg saw_stall, saw_cycle, saw_change;
  wire [15:0] edges = {refs3, refs2, refs1, refs0};
  always @(posedge clk_sync) begin
    saw_stall <= legal && !rst_sync && st == 13 && !stats_ready &&
                 edges == 16'h0112 && present == 15;
    saw_cycle <= legal && !rst_sync && transfer && edges == 16'h0112 && present == 15;
    saw_change <= legal && !rst_sync && incoming && secondary && !new_epoch && present[idx] &&
                  p_hv[idx] && |p_reach[idx] && graph[idx] != 0 && dependencies == 0 && inserted;
  end
  (* keep *) wire c_stall = saw_stall && st == 13 && pending_refs == 7 &&
                            present == 15 && initialized == 15;
  (* keep *) wire c_purge = saw_cycle && st == 0 && present == 8 && initialized == 8;
  (* keep *) wire c_change = saw_change && !p_hv[prev_idx] && p_reach[prev_idx] == 1 && rm == 1;
