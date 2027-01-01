# SPDX-License-Identifier: Apache-2.0
#
# vivado -mode batch -source tools/vivado/bringup_debug.tcl \
#     -tclargs <generated split-clock RTL directory> <output directory> [--load-test | --sfd-latency]

if {$argc < 2 || $argc > 3 || ($argc == 3 && [lindex $argv 2] ni {--load-test --sfd-latency})} {
    error "expected <generated split-clock RTL directory> <output directory> with optional --load-test or --sfd-latency"
}
set load_test [expr {$argc == 3}]
set sfd_latency [expr {$argc == 3 && [lindex $argv 2] eq "--sfd-latency"}]
set src [file normalize [lindex $argv 0]]
set outdir [file normalize [lindex $argv 1]]
set reports [file join $outdir reports]
set script_dir [file dirname [file normalize [info script]]]
set root [file normalize [file join $script_dir .. ..]]
file mkdir $reports
source [file join $script_dir lib.tcl]
if {[info exists ::env(GLAUCIDE_SERIAL_SYNTH)] && $::env(GLAUCIDE_SERIAL_SYNTH) eq "1"} {
    set_param general.maxThreads 2
    set_param synth.maxThreads 1
} else {
    set_param general.maxThreads 8
}

proc read_text {path} {
    set fd [open $path r]
    set content [read $fd]
    close $fd
    return $content
}

proc replace_one {text from to} {
    set first [string first $from $text]
    if {$first < 0 || $first != [string last $from $text]} {
        error "expected one split-clock RTL anchor: $from"
    }
    return [string replace $text $first [expr {$first + [string length $from] - 1}] $to]
}

proc write_text {path content} {
    set fd [open $path w]
    puts -nonewline $fd $content
    close $fd
}

# Add observation-only wiring to copies of the generated split-clock RTL.
set top [read_text [file join $src arty_top.v]]
set top [replace_one $top {  output phy_ready
);} {  output phy_ready,
  output debug_uart_tx
);}]
set top [replace_one $top {  arty_top_core core(
} {  arty_top_core core(
    .debug_phy({link_up, id_ok, phy_ready}),
    .debug_uart_tx(debug_uart_tx),
}]
set top [replace_one $top {module arty_top_core(
} {module arty_top_core(
  input [2:0] debug_phy,
  output debug_uart_tx,
}]
if {![regexp {\.stepped\((stepped(?:_o)?)\)} $top _ stepped_wire]} {
    error "missing generated clock step signal"
}
set top [replace_one $top {  arty_top_core_sync sync(
} [string map [list @STEP@ $stepped_wire] {
  wire [30:0] debug_discipline;
  reg debug_step_applied;
  always @(posedge clk) begin
    if (rst) debug_step_applied <= 1'b0;
    else if (@STEP@) debug_step_applied <= 1'b1;
  end
  arty_top_core_sync sync(
    .debug_discipline(debug_discipline),
}]]
set top [replace_one $top {module arty_top_core_sync(
} {module arty_top_core_sync(
  output [30:0] debug_discipline,
}]
set top [replace_one $top {  arty_top_core_sync_engine engine(
} {  arty_top_core_sync_engine engine(
    .debug_discipline(debug_discipline),
}]
set top [replace_one $top {module arty_top_core_sync_engine(
} {module arty_top_core_sync_engine(
  output [30:0] debug_discipline,
}]
set top [replace_one $top {  arty_top_core_sync_engine_filter filter(
} {
  // Observe the accepted PeerStat and Selected handshakes in their own clock.
  wire debug_stat = st_rx_valid & st_rx_ready;
  wire debug_peer_valid = st_rx_data[434];
  wire [63:0] debug_peer_disp = st_rx_data[305:242];
  reg [63:0] debug_last_t4;
  reg [11:0] debug_disp_q8;
  reg [6:0] debug_seen;
  // Saturating event counts in previously reserved status bits. They survive
  // short transitions that a periodic UART snapshot cannot otherwise see.
  reg [2:0] debug_empty_selection;
  reg [1:0] debug_servo_loss, debug_sync_loss;
  reg debug_prev_servo, debug_prev_sync;
  always @(posedge clk_sync) begin
    if (rst_sync) begin
      debug_last_t4 <= 0;
      debug_disp_q8 <= 0;
      debug_seen <= 0;
      debug_empty_selection <= 0;
      debug_servo_loss <= 0;
      debug_sync_loss <= 0;
      debug_prev_servo <= 0;
      debug_prev_sync <= 0;
    end else begin
      debug_prev_servo <= ssync;
      debug_prev_sync <= synced;
      if (sel_rx_valid && sel_rx_ready && !sel_rx_data[492] && synced && debug_empty_selection != 3'd7)
        debug_empty_selection <= debug_empty_selection + 1'b1;
      if (debug_prev_servo && !ssync && debug_servo_loss != 2'd3)
        debug_servo_loss <= debug_servo_loss + 1'b1;
      if (debug_prev_sync && !synced && debug_sync_loss != 2'd3)
        debug_sync_loss <= debug_sync_loss + 1'b1;
      if (debug_stat) debug_seen[0] <= 1'b1;
      if (debug_stat && debug_peer_valid) begin
        debug_seen[1] <= 1'b1;
        if (debug_seen[1] && st_rx_data[63:0] != debug_last_t4)
          debug_seen[2] <= 1'b1;
        if (debug_peer_disp < 64'h0000000180000000)
          debug_seen[3] <= 1'b1;
        debug_last_t4 <= st_rx_data[63:0];
        debug_disp_q8 <= debug_peer_disp[35:24];
      end
      if (sel_rx_valid && sel_rx_ready && sel_rx_data[492]) debug_seen[4] <= 1'b1;
      if (sv_rx_valid && sv_rx_ready && sv_rx_data[492]) debug_seen[5] <= 1'b1;
      if (step_en) debug_seen[6] <= 1'b1;
    end
  end
  assign debug_discipline = {debug_empty_selection, debug_servo_loss, debug_sync_loss, state_o, synced, ssync, debug_seen, debug_disp_q8};
  arty_top_core_sync_engine_filter filter(
}]
set load_wiring {}
set load_events {}
set event_count 16
set status_words 1
set load_status {}
set server_debug {}
if {$load_test} {
    set event_count 32
    set status_words 27
    set load_status {debug_samples, debug_peers, }
    set load_events {,
      debug_load_events,
      debug_xleave,
      debug_client_rejects}
    set server_debug {    .debug_xleave(debug_xleave),
}
    set top [replace_one $top {module arty_top_core_server(
} {module arty_top_core_server(
  output [3:0] debug_xleave,
}]
    set top [replace_one $top {  reg [3:0] xl_events = 4'h0;
} {  reg [3:0] xl_events = 4'h0;
  assign debug_xleave = xl_events;
}]
    set top [replace_one $top {  wire [30:0] debug_discipline;
} {  wire [30:0] debug_discipline;
  wire [543:0] debug_samples;
  wire [287:0] debug_peers;
}]
    foreach block {sync sync_engine} {
        set top [replace_one $top "module arty_top_core_${block}(\n" \
            "module arty_top_core_${block}(\n  output \[543:0\] debug_samples,\n  output \[287:0\] debug_peers,\n"]
    }
    foreach inst {{arty_top_core_sync sync} {arty_top_core_sync_engine engine}} {
        set top [replace_one $top "  ${inst}(\n" "  ${inst}(\n    .debug_samples(debug_samples),\n    .debug_peers(debug_peers),\n"]
    }
    foreach field {{input [379:0] samples_data} {wire [485:0] st_rx_data} {wire [543:0] sv_rx_data} {wire [543:0] sel_rx_data}} {
        if {[string first $field $top] < 0} { error "missing debug signal $field" }
    }
    set top [replace_one $top {  arty_top_core_sync_engine_filter filter(
} {  arty_debug_samples samples_monitor (
    .clk(clk_sync), .rst(rst_sync),
    .sample_fire(samples_valid & samples_ready), .sample_data(samples_data),
    .stat_fire(st_rx_valid & st_rx_ready), .stat_data(st_rx_data[452:0]),
    .servo_fire(sv_rx_valid & sv_rx_ready), .servo_data(sv_rx_data[508:0]),
    .snapshot(debug_samples)
  );
  arty_debug_peers peer_monitor (
    .clk(clk_sync), .rst(rst_sync), .epoch(time_rw[15:0]),
    .sample_fire(samples_valid & samples_ready), .sample_data(samples_data),
    .stat_fire(st_rx_valid & st_rx_ready), .stat_data(st_rx_data[452:0]),
    .select_fire(sel_rx_valid & sel_rx_ready), .select_data(sel_rx_data[508:0]),
    .snapshot(debug_peers)
  );
  arty_top_core_sync_engine_filter filter(
}]
    set top [replace_one $top {module arty_top_core_client(
} {module arty_top_core_client(
  output [5:0] debug_client_rejects,
}]
    set top [replace_one $top {  arty_top_core_client client(
} {  wire [5:0] debug_client_rejects;
  arty_top_core_client client(
    .debug_client_rejects(debug_client_rejects),
}]
    set top [replace_one $top {  wire authenticated;
} {  wire authenticated;
  assign debug_client_rejects = {
    rx_done & ~rx_ok,
    is_verify_done & ~authenticated,
    is_chk & ~wait_tx & ~candidate,
    is_chk & ~wait_tx & candidate & ~ready_t1,
    is_chk & candidate & ready_t1 & late,
    is_chk & auth & unusable
  };
}]
    set load_wiring {
  wire [5:0] debug_load_events;
  wire [3:0] debug_xleave;
  arty_debug_load load_monitor (
    .clk_net(clk_net), .rst_net(rst_net),
    .clk_rx(clk_rx), .rst_rx(rst_rx), .rx_sfd(rx_sfd),
    .clk_tx(clk_tx), .rst_tx(rst_tx), .tx_sfd(tx_sfd), .tx_underrun(tx_underrun),
    .reply_fire(rp_tx_valid & rp_tx_ready), .reply_last(rp_tx_data[1]),
    .reply_stratum(rp_tx_data[29:22]), .events(debug_load_events)
  );
}
    # Expired replies still have an internal launch slot. Count the D
    # nibble only if the MAC drives it. A later cut cannot undo that edge.
    # Older split profiles expose only the unqualified SFD input.
    if {[string first {  output tx_mute} $top] >= 0} {
        set load_wiring [replace_one $load_wiring {.tx_sfd(tx_sfd)} {.tx_sfd(tx_sfd & ~tx_mute)}]
    }
}
if {$sfd_latency} {
    incr status_words 18
    append load_status {debug_sfd_latency, }
    foreach module {arty_top_core_tx_path arty_top_core_tx_path_store} {
        set top [replace_one $top "module ${module}(\n" "module ${module}(\n  output debug_sfd_toggle,\n  output \[32:0\] debug_sfd_sample,\n"]
    }
    foreach instance {{arty_top_core_tx_path tx_path} {arty_top_core_tx_path_store store}} {
        set top [replace_one $top "  ${instance}(\n" "  ${instance}(\n    .debug_sfd_toggle(debug_sfd_toggle),\n    .debug_sfd_sample(debug_sfd_sample),\n"]
    }
    # The TAP observes the original cookie queue and success event in the
    # 100 MHz domain. No modification of the datapath or completion tag.
    set top [replace_one $top {  assign cookie_data = (ntp ? {prefix, cookie} : 76'b0000000000000000000000000000000000000000000000000000000000000000000000000000);
} {  assign cookie_data = (ntp ? {prefix, cookie} : 76'b0000000000000000000000000000000000000000000000000000000000000000000000000000);
  arty_debug_sfd_source debug_sfd_source (
    .clk(clk), .rst(rst), .commit(commit),
    .write_slot(cookie_wr[5:0]), .read_slot(cookie_rd[5:0]),
    .header_port(wr & length_word), .destination_port(frames_data[37:22]),
    .reply(ntp & ~ntp_request), .ipv6(ip6), .signed_reply(signed_reply),
    .tx_done(ok_e), .rx_stamp(cookie_head[63:0]), .tx_stamp(capv),
    .toggle(debug_sfd_toggle), .sample(debug_sfd_sample)
  );
}]
    append load_wiring {
  wire debug_sfd_toggle;
  wire [32:0] debug_sfd_sample;
  wire [575:0] debug_sfd_latency;
  arty_debug_sfd_ring debug_sfd_ring (
    .clk(clk_net), .rst(rst_net), .toggle(debug_sfd_toggle),
    .sample(debug_sfd_sample), .snapshot(debug_sfd_latency)
  );
}
}
set top [replace_one $top {  arty_top_core_server server(
} [string map [list @WIRING@ $load_wiring @EVENTS@ $event_count @LOAD@ $load_events @STATUS@ $load_status @WORDS@ $status_words @SERVER@ $server_debug] {
  // FrameWord32 is packed {data[31:0], keep[3:0], last, err}.
  wire debug_rx_end = rxf_rx_valid & rxf_rx_ready & rxf_rx_data[1];
  wire debug_fcs_error = fcf_rx_valid & fcf_rx_ready & fcf_rx_data[1] & fcf_rx_data[0];
  @WIRING@
  arty_debug_uart #(.EVENTS(@EVENTS@), .STATUS_WORDS(@WORDS@)) debug_uart (
    .clk(clk_net),
    .rst(rst_net),
    .phy(debug_phy),
    .status({@STATUS@debug_step_applied, debug_discipline}),
    .events({
      debug_rx_end,
      debug_fcs_error,
      arpm_rx_valid & arpm_rx_ready,
      i4m_rx_valid & i4m_rx_ready,
      i6m_rx_valid & i6m_rx_ready,
      s4m_rx_valid & s4m_rx_ready,
      s6m_rx_valid & s6m_rx_ready,
      rm_rx_valid & rm_rx_ready,
      ef_rx_valid & ef_rx_ready & ef_rx_data[1],
      ef_rx_valid & ~ef_rx_ready,
      lr_rx_valid & lr_rx_ready & lr_rx_data[48],
      lr_rx_valid & lr_rx_ready & ~lr_rx_data[48],
      cq4_tx_valid & cq4_tx_ready,
      c4m_rx_valid & c4m_rx_ready,
      smp_tx_valid & smp_tx_ready,
      miss_tx_valid & miss_tx_ready@LOAD@
    }),
    .tx(debug_uart_tx)
  );
  arty_top_core_server server(
@SERVER@}]]
set board [read_text [file join $src arty_top_board.v]]
set board [replace_one $board {  input  wire       eth_crs
);} {  input  wire       eth_crs,
  output wire       debug_uart_tx
);}]
set board [replace_one $board {    .phy_ready(phy_ready)
} {    .phy_ready(phy_ready),
    .debug_uart_tx(debug_uart_tx)
}]
set generated [file join $outdir rtl]
file mkdir $generated
write_text [file join $generated arty_top.v] $top
write_text [file join $generated arty_top_board.v] $board

set sources [list [file join $generated arty_top.v] [file join $src arty_reset.v] \
    [file join $generated arty_top_board.v] [file join $root rtl hdl arty_debug_uart.v]]
if {$load_test} {
    lappend sources [file join $root rtl hdl arty_debug_load.v] [file join $root rtl hdl arty_debug_samples.v] [file join $root rtl hdl arty_debug_peers.v]
}
if {$sfd_latency} {
    lappend sources [file join $root rtl hdl arty_debug_sfd.v]
}
read_verilog $sources
read_constraints $root $script_dir
read_xdc [file join $script_dir bringup_debug.xdc]
synth_design -top arty_top_board -part xc7a100tcsg324-1 -flatten_hierarchy rebuilt
source [file join $script_dir reset_distribution.tcl]
write_checkpoint -force [file join $outdir post_synth.dcp]
# Allow implementation comparisons to reopen a fresh synthesis checkpoint.
if {[info exists ::env(GLAUCIDE_SYNTH_ONLY)] && $::env(GLAUCIDE_SYNTH_ONLY) eq "1"} {
    close_design
    return
}

set clocks [get_clocks {clkout0_sys clkout1_25 clkout2_net}]
if {[llength $clocks] != 3} { error "expected the three related MMCM clocks" }
set_clock_uncertainty -hold 0.050 $clocks
opt_design
place_design
write_checkpoint -force [file join $outdir post_place.dcp]
phys_opt_design -directive Explore
route_design
write_checkpoint -force [file join $outdir post_route.dcp]
report_timing_summary -delay_type min_max -report_unconstrained \
    -file [file join $reports timing_hold50.rpt]
report_route_status -file [file join $reports route_status.rpt]
report_utilization -file [file join $reports utilization.rpt]
report_utilization -hierarchical -hierarchical_depth 8 -hierarchical_min_primitive_count 40 \
    -file [file join $reports utilization_hier.rpt]
report_cdc -summary -file [file join $reports cdc_summary.rpt]
report_drc -ruledeck bitstream_checks -file [file join $reports bitstream_checks.rpt]
set setup [worst_slack max]
set hold [worst_slack min]
puts "50 ps hold budget: WNS=$setup ns WHS=$hold ns"
if {$setup eq "" || $hold eq "" || $setup < 0 || $hold < 0} {
    error "timing failure: see reports/timing_hold50.rpt"
}
set bitstream [expr {$load_test ? "arty_ntp_load.bit" : "arty_ntp_debug.bit"}]
write_bitstream -force [file join $outdir $bitstream]
