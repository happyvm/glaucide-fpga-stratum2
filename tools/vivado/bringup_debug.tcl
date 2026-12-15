# SPDX-License-Identifier: Apache-2.0
#
# vivado -mode batch -source tools/vivado/bringup_debug.tcl \
#     -tclargs <generated split-clock RTL directory> <output directory>

if {$argc != 2} { error "expected <generated split-clock RTL directory> <output directory>" }
set src [file normalize [lindex $argv 0]]
set outdir [file normalize [lindex $argv 1]]
set reports [file join $outdir reports]
set script_dir [file dirname [file normalize [info script]]]
set root [file normalize [file join $script_dir .. ..]]
file mkdir $reports
source [file join $script_dir lib.tcl]
set_param general.maxThreads 8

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
set top [replace_one $top {  arty_top_core_server server(
} {
  // FrameWord32 is packed {data[31:0], keep[3:0], last, err}.
  wire debug_rx_end = rxf_rx_valid & rxf_rx_ready & rxf_rx_data[1];
  wire debug_fcs_error = fcf_rx_valid & fcf_rx_ready & fcf_rx_data[1] & fcf_rx_data[0];
  arty_debug_uart #(.EVENTS(16)) debug_uart (
    .clk(clk_net),
    .rst(rst_net),
    .phy(debug_phy),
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
      miss_tx_valid & miss_tx_ready
    }),
    .tx(debug_uart_tx)
  );
  arty_top_core_server server(
}]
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

read_verilog [list [file join $generated arty_top.v] [file join $src arty_reset.v] \
    [file join $generated arty_top_board.v] [file join $root rtl hdl arty_debug_uart.v]]
read_constraints $root $script_dir
read_xdc [file join $script_dir bringup_debug.xdc]
synth_design -top arty_top_board -part xc7a100tcsg324-1 -flatten_hierarchy rebuilt
write_checkpoint -force [file join $outdir post_synth.dcp]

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
report_cdc -summary -file [file join $reports cdc_summary.rpt]
report_drc -ruledeck bitstream_checks -file [file join $reports bitstream_checks.rpt]
set setup [worst_slack max]
set hold [worst_slack min]
puts "50 ps hold budget: WNS=$setup ns WHS=$hold ns"
if {$setup eq "" || $hold eq "" || $setup < 0 || $hold < 0} {
    error "timing failure: see reports/timing_hold50.rpt"
}
write_bitstream -force [file join $outdir arty_ntp_debug.bit]
