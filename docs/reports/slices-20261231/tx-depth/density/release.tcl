# SPDX-License-Identifier: Apache-2.0
# Inspect a routed checkpoint in memory only. Do not write a DCP or bitstream.
if {$argc != 3} {error "expected post_route.dcp, row limit, new report directory"}
lassign $argv input bottom dest
if {$bottom ni {25 39} || [file exists $dest]} {error "bad envelope or directory"}
set_param general.maxThreads 2
open_checkpoint $input
file mkdir $dest
set sites [get_sites SLICE_*]
set occupied [lsort -unique [get_property LOC [get_cells -hier -filter {IS_PRIMITIVE && LOC =~ SLICE_*}]]]
foreach site $occupied {
    if {![regexp {Y([0-9]+)$} $site -> row] || $row < $bottom} {error "unexpected occupancy $site"}
}
set blocked [filter $sites {PROHIBIT == 1}]
if {[llength $sites] != 15850 || [llength $blocked] != 82*$bottom} {error "bad reservation count"}
foreach site [get_property NAME $blocked] {
    if {![regexp {Y([0-9]+)$} $site -> row] || $row >= $bottom} {error "unexpected reservation $site"}
}
set_property PROHIBIT false $blocked
set remaining [llength [filter $sites {PROHIBIT == 1}]]
if {$remaining != 0} {error "failed to release all sites"}
report_route_status -file [file join $dest route_status.rpt]
report_utilization -file [file join $dest utilization.rpt]
report_timing_summary -delay_type min_max -file [file join $dest timing.rpt]
report_drc -ruledeck bitstream_checks -file [file join $dest drc.rpt]
set fd [open [file join $dest release.csv] {WRONLY CREAT EXCL}]
puts $fd "rows,occupied,prohibited_before,prohibited_after,setup_ns,hold_ns"
set setup [get_property SLACK [get_timing_paths -delay_type max -max_paths 1]]
set hold [get_property SLACK [get_timing_paths -delay_type min -max_paths 1]]
puts $fd "$bottom,[llength $occupied],[llength $blocked],$remaining,$setup,$hold"
close $fd
close_design
