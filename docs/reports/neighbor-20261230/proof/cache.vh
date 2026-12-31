// SPDX-License-Identifier: Apache-2.0
// Read-only monitor inserted after the assignments of a generated module.
// Define CHECK_ARP for the IPv4 cache, CHECK_AGE for the candidate.
  wire [3:0] mon_live = {v3,v2,v1,v0};
  wire [3:0] mon_we = {w3,w2,w1,w0};
  wire [47:0] mon_mac [0:3];
  assign mon_mac[0] = mac0;
  assign mon_mac[1] = mac1;
  assign mon_mac[2] = mac2;
  assign mon_mac[3] = mac3;
`ifdef CHECK_ARP
  localparam MON_IP = 32;
  wire [31:0] mon_learn_ip = spa;
  wire [31:0] mon_write_ip = learn_ip;
  wire [47:0] mon_write_mac = learn_mac;
  wire mon_learn = dec && op == 2 && tha_ok && wait_rw && spa == req_ip &&
                   spa != 0 && sha != 0;
  wire mon_room = lookup_rsp_ready;
  wire mon_reply = lookup_rsp_valid;
  wire [48:0] mon_payload = lookup_rsp_data;
  wire mon_commit = |learn_w;
`else
  localparam MON_IP = 128;
  wire [127:0] mon_learn_ip = learn_data[175:48];
  wire [127:0] mon_write_ip = mon_learn_ip;
  wire [47:0] mon_write_mac = learn_data[47:0];
  wire mon_learn = learn_valid;
  wire mon_room = rsp_ready;
  wire mon_reply = rsp_valid;
  wire [48:0] mon_payload = rsp_data;
  wire mon_commit = 1'b0;
`endif
  wire [MON_IP-1:0] mon_ip [0:3];
  assign mon_ip[0] = ip0;
  assign mon_ip[1] = ip1;
  assign mon_ip[2] = ip2;
  assign mon_ip[3] = ip3;
  wire [3:0] mon_visible, mon_hits, mon_matches;
  genvar i;
`ifdef CHECK_AGE
  localparam [26:0] MON_LAST = 27'd49999999;
  wire mon_step = age_div == MON_LAST;
  wire [7:0] mon_age [0:3];
  assign mon_age[0] = age0;
  assign mon_age[1] = age1;
  assign mon_age[2] = age2;
  assign mon_age[3] = age3;
  wire mon_legal = age_div <= MON_LAST && age0 <= 128 && age1 <= 128 &&
                   age2 <= 128 && age3 <= 128;
`endif
  generate
    for (i = 0; i < 4; i = i+1) begin: comparisons
`ifdef CHECK_AGE
      assign mon_visible[i] = mon_live[i] && mon_age[i] < 128;
`else
      assign mon_visible[i] = mon_live[i];
`endif
      assign mon_hits[i] = mon_visible[i] && mon_ip[i] == lookup_data;
      assign mon_matches[i] = mon_live[i] && mon_ip[i] == mon_learn_ip;
    end
  endgenerate
  // The lookup response comes from the current banks. The learning
  // destination still includes matching rows that are no longer visible.
  wire [3:0] mon_first = mon_hits & -mon_hits;
  wire [47:0] mon_chosen = ({48{mon_first[0]}} & mac0) | ({48{mon_first[1]}} & mac1) |
                           ({48{mon_first[2]}} & mac2) | ({48{mon_first[3]}} & mac3);
  wire mon_query = lookup_valid && mon_room && !mon_commit;
  wire mon_lookup_ok = lookup_ready == mon_query && mon_reply == mon_query &&
                       (!mon_query || mon_payload == {|mon_hits, mon_chosen});
  wire [3:0] mon_dest = |mon_matches ? mon_matches : (4'b0001 << rr);
  wire [3:0] mon_issue = mon_learn ? mon_dest : 0;
  wire [1:0] mon_next_rr = rr + (mon_learn && !(|mon_matches));
`ifdef CHECK_ARP
  wire [3:0] mon_write = learn_w;
  wire [1:0] mon_expected_rr = mon_next_rr;
  wire [3:0] mon_resolved;
  generate
    for (i = 0; i < 4; i = i+1) begin: inhibition
      assign mon_resolved[i] = mon_visible[i] && mon_ip[i] == resolve_data;
    end
  endgenerate
  wire mon_idle_tx = !(tx_st && tx_req);
  wire mon_pending = wait_rw && resolve_data == req_ip;
  wire mon_free = !wait_rw && mon_idle_tx;
  wire mon_request = resolve_valid && !mon_commit && (|mon_resolved || mon_pending || mon_free);
  wire mon_start = mon_request && !(|mon_resolved) && mon_free;
  wire mon_repeat = mon_request && !(|mon_resolved) && mon_pending && mon_idle_tx && !req_pend;
  wire mon_ports = learn == mon_learn && rs_hit == |mon_resolved && resolve_ready == mon_request &&
                   set_new == mon_start && set_re == mon_repeat;
  reg [3:0] mon_expected_queue;
  reg [31:0] mon_queued_ip, mon_target;
  reg [47:0] mon_queued_mac;
  reg mon_expect_start;
  always @(posedge clk_net) begin
    mon_expected_queue <= rst_net || flush ? 0 : mon_issue;
    mon_queued_ip <= spa;
    mon_queued_mac <= sha;
    mon_target <= resolve_data;
    mon_expect_start <= !rst_net && !flush && !mon_learn && (mon_start || mon_repeat);
  end
  wire mon_queue_ok = learn_w == mon_expected_queue &&
      (!mon_commit || (learn_ip == mon_queued_ip && learn_mac == mon_queued_mac)) &&
      (!mon_expect_start || (wait_rw && req_pend && req_ip == mon_target && tmo == 0));
  wire mon_queue_empty = learn_w == 0;
`else
  wire [3:0] mon_write = mon_issue;
  wire [1:0] mon_expected_rr = flush ? 0 : mon_next_rr;
  wire mon_ports = learn_ready == learn_valid;
  wire mon_queue_ok = 1'b1;
  wire mon_queue_empty = 1'b1;
`endif

  reg mon_reset;
  reg [3:0] mon_expected_live;
  reg [1:0] mon_rr;
  reg [MON_IP-1:0] mon_expected_ip [0:3];
  reg [47:0] mon_expected_mac [0:3];
  wire [3:0] mon_bank_ok;
  always @(posedge clk_net) begin
    mon_reset <= rst_net;
    mon_expected_live <= rst_net || flush ? 0 : mon_live | mon_write;
    mon_rr <= rst_net ? 0 : mon_expected_rr;
  end
  generate
    for (i = 0; i < 4; i = i+1) begin: banks
      always @(posedge clk_net) begin
        mon_expected_ip[i] <= mon_write[i] ? mon_write_ip : mon_ip[i];
        mon_expected_mac[i] <= mon_write[i] ? mon_write_mac : mon_mac[i];
      end
      assign mon_bank_ok[i] = !mon_live[i] || (mon_ip[i] == mon_expected_ip[i] &&
                                                mon_mac[i] == mon_expected_mac[i]);
    end
  endgenerate
`ifdef CHECK_AGE
  reg mon_legal_before;
  reg [26:0] mon_expected_div;
  reg [7:0] mon_expected_age [0:3];
  wire [3:0] mon_age_ok;
  always @(posedge clk_net) begin
    mon_legal_before <= mon_legal;
    mon_expected_div <= rst_net || mon_step ? 0 : age_div + 1;
  end
  generate
    for (i = 0; i < 4; i = i+1) begin: aging
      always @(posedge clk_net)
        mon_expected_age[i] <= rst_net || flush || mon_write[i] ? 0 :
            mon_age[i] + (mon_step && mon_age[i] < 128);
      assign mon_age_ok[i] = mon_age[i] == mon_expected_age[i];
    end
  endgenerate
  wire mon_zero = {age_div, age3, age2, age1, age0} == 0;
  wire mon_timer = !mon_legal_before || (mon_legal && age_div == mon_expected_div && &mon_age_ok);
  wire mon_clock = age_tick == mon_step;
`else
  wire mon_zero = 1'b1;
  wire mon_timer = 1'b1;
  wire mon_clock = 1'b1;
`endif
  (* keep *) wire checked_init = mon_live == 0 && rr == 0 && mon_queue_empty && mon_zero;
  (* keep *) wire checked_ports = mon_lookup_ok && mon_ports && mon_clock && mon_we == mon_write &&
                                  {lh3,lh2,lh1,lh0} == mon_matches;
  (* keep *) wire checked_step = (!mon_reset || checked_init) && mon_live == mon_expected_live &&
                                 rr == mon_rr && &mon_bank_ok && mon_queue_ok && mon_timer;

  // Local witnesses, independent of the universal proof above.
  wire mon_alone = mon_live == 1 && ip0 != 0 && mac0 != 0;
  wire mon_lookup0 = !rst_net && mon_alone && lookup_data == ip0 && mon_query;
  wire mon_return0 = mon_lookup0 && mon_payload == {1'b1,mac0};
  reg mon_saw_flush, mon_saw_overwrite;
  reg [47:0] mon_replacement;
  always @(posedge clk_net) begin
    mon_saw_flush <= mon_return0 && flush;
    mon_saw_overwrite <= !rst_net && !flush && mon_alone && mon_write == 1 &&
                         mon_write_ip == ip0 && mon_write_mac != 0 && mon_write_mac != mac0 &&
                         lookup_valid && mon_room && lookup_data == ip0 &&
                         (mon_commit ? !lookup_ready : mon_return0);
    mon_replacement <= mon_write_mac;
  end
  (* keep *) wire c_flush = mon_saw_flush && mon_live == 0;
  (* keep *) wire c_overwrite = mon_saw_overwrite && mon_return0 && mac0 == mon_replacement;
`ifdef CHECK_AGE
  reg mon_saw_end, mon_saw_hold, mon_saw_renew, mon_saw_learn, mon_saw_stall, mon_saw_idle;
  wire mon_boundary = !rst_net && !flush && mon_legal && mon_alone && mon_step;
  wire mon_expired = mon_lookup0 && mon_payload == 0 && age0 == 128;
  always @(posedge clk_net) begin
    mon_saw_stall <= mon_boundary && lookup_valid && lookup_data == ip0 && !mon_room &&
                     !lookup_ready && age0 == 127 && mon_write == 0;
    mon_saw_idle <= !rst_net && !flush && mon_legal && mon_step && !lookup_valid &&
                    !mon_learn && mon_write == 0 && mon_live == 3 && ip0 != ip1 &&
                    mac0 != 0 && mac1 != 0 && age0 == 127 && age1 == 126;
    mon_saw_end <= mon_boundary && mon_return0 && age0 == 127 && mon_write == 0;
    mon_saw_hold <= mon_boundary && mon_expired && mon_write == 0;
    mon_saw_renew <= mon_boundary && age0 == 128 && mon_write == 1 &&
                     mon_write_ip == ip0 && mon_write_mac != mac0 && mon_write_mac != 0 &&
                     lookup_valid && lookup_data == ip0 && mon_room &&
                     (mon_commit ? !lookup_ready : mon_expired);
    mon_saw_learn <= mon_boundary && age0 == 128 && rr == 2 && mon_learn &&
                     mon_learn_ip == ip0 && mon_expired;
  end
  (* keep *) wire c_stall = mon_saw_stall && mon_expired;
  (* keep *) wire c_idle = mon_saw_idle && mon_visible == 2 && age0 == 128 && age1 == 127;
  (* keep *) wire c_expire = mon_saw_end && mon_expired;
  (* keep *) wire c_hold = mon_saw_hold && mon_expired;
  (* keep *) wire c_renew = mon_saw_renew && mon_return0 && age0 == 0 && mac0 == mon_replacement;
`ifdef CHECK_ARP
  reg mon_saw_resolve;
  always @(posedge clk_net)
    mon_saw_resolve <= mon_boundary && mon_expired && mon_start && resolve_data == ip0;
  (* keep *) wire c_resolve = mon_saw_resolve && wait_rw && req_pend && req_ip == ip0;
  (* keep *) wire c_learn = mon_saw_learn && learn_w == 1 && rr == 2;
`else
  (* keep *) wire c_learn = mon_saw_learn && mon_live == 1 && rr == 2 && age0 == 0;
`endif
`endif
