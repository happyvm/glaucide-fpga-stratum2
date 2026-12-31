# SPDX-License-Identifier: Apache-2.0
# Alternative placement from the same pre-optimization netlist. No bitstream.
if {$argc != 3} {error "expected post_synth.dcp, fresh output directory and directive"}
set directive [lindex $argv 2]
if {$directive ni {Explore AltSpreadLogic_high}} {error "unexpected placement directive"}
set outdir [file normalize [lindex $argv 1]]
if {[file exists $outdir]} {error "output directory already exists"}
set reports [file join $outdir reports]
file mkdir $reports
set_param general.maxThreads 2
open_checkpoint [lindex $argv 0]
set clocks [get_clocks {clkout0_sys clkout1_25 clkout2_net}]
if {[llength $clocks] != 3} {error "expected the three related MMCM clocks"}
set_clock_uncertainty -hold 0.050 $clocks
opt_design
place_design -directive $directive
phys_opt_design -directive Explore
route_design
write_checkpoint -force [file join $outdir post_route.dcp]
report_timing_summary -delay_type min_max -report_unconstrained \
    -file [file join $reports timing_hold50.rpt]
report_route_status -file [file join $reports route_status.rpt]
report_utilization -file [file join $reports utilization.rpt]
report_cdc -summary -file [file join $reports cdc_summary.rpt]
report_drc -ruledeck bitstream_checks -file [file join $reports bitstream_checks.rpt]
source [file join [file dirname [info script]] ../cdc-20261230/gray.tcl]
foreach kind {max min} {
    set path [get_timing_paths -delay_type $kind -max_paths 1]
    if {[llength $path] != 1} {error "missing $kind timing"}
    set slack [get_property SLACK $path]
    puts "$kind slack $slack ns"
    if {$slack < 0} {error "timing failure $kind"}
}
close_design
