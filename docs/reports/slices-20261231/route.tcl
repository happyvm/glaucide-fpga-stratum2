# SPDX-License-Identifier: Apache-2.0
# Compare implementations of the exact same SFD post-synthesis checkpoint.
if {$argc ni {4 5}} {error "expected post_synth.dcp, new route folder, optimization, placement and optional reset experiment"}
lassign $argv input outdir opt placement reset_trial
if {$opt ni {Default ExploreArea ExploreSequentialArea}} {error "unknown optimization"}
if {$placement ni {Default AltSpreadLogic_high AltSpreadLogic_medium}} {error "unknown placement"}
if {[file exists $outdir]} {error "use a fresh route directory"}
set reports [file join $outdir reports]
file mkdir $reports
set_param general.maxThreads 2
open_checkpoint $input
if {[get_property PART [current_design]] ne "xc7a100tcsg324-1"} {error "wrong part"}
set clocks [get_clocks {clkout0_sys clkout1_25 clkout2_net}]
if {[llength $clocks] != 3} {error "expected three related clocks"}
set_clock_uncertainty -hold 0.050 $clocks
set bottom 0
if {$reset_trial in {floor25 floor39}} {
    set bottom [string range $reset_trial 5 end]
    set reset_trial net_auto
}
set channel_width 0
if {$reset_trial in {chan4 chan8}} {
    set channel_width [string index $reset_trial end]
    set reset_trial net_auto
}
set merge [expr {$reset_trial in {merge region_merge region_both}}]
set skip_psip [expr {$reset_trial in {region_nopsip region_both}}]
if {$reset_trial in {region_merge region_nopsip region_both}} {
    puts "Region comparison: merge=$merge skip_psip=$skip_psip"
    set reset_trial region
}
if {$reset_trial ne ""} {
    if {$opt ne "ExploreArea" || $placement ne "AltSpreadLogic_high"} {error "expected area"}
    if {$reset_trial ne "merge"} {
        source [file join [file dirname [info script]] density reset.tcl]
    }
}
if {$opt eq "Default"} {
    opt_design
} else {
    opt_design -directive $opt
}
if {$merge} {
    opt_design -control_set_merge
}
if {$bottom} {
    source [file join [file dirname [info script]] tx-depth density envelope.tcl]
}
if {$channel_width} {
    source [file join [file dirname [info script]] channel-place group.tcl]
    group_channels $channel_width
}
if {$skip_psip} {
    place_design -directive $placement -no_psip
} else {
    place_design -directive $placement
}
phys_opt_design -directive Explore
route_design
write_checkpoint [file join $outdir post_route.dcp]
if {$channel_width} {
    check_channels $channel_width [file join $reports groups.tsv]
}
report_utilization -hierarchical -hierarchical_depth 8 -hierarchical_min_primitive_count 40 \
    -file [file join $reports utilization_hier.rpt]
report_utilization -file [file join $reports utilization.rpt]
report_route_status -file [file join $reports route_status.rpt]
report_timing_summary -delay_type min_max -report_unconstrained -file [file join $reports timing_hold50.rpt]
report_cdc -summary -file [file join $reports cdc_summary.rpt]
report_drc -ruledeck bitstream_checks -file [file join $reports bitstream_checks.rpt]
foreach kind {max min} {
    set path [get_timing_paths -delay_type $kind -max_paths 1]
    if {[llength $path] != 1} {error "missing $kind timing"}
    set slack [get_property SLACK $path]
    puts "$kind slack $slack ns"
    if {$slack < 0} {error "timing failure $kind"}
}
source [file join [file dirname [info script]] ../cdc-20261230/gray.tcl]
close_design
