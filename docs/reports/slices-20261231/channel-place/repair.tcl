# SPDX-License-Identifier: Apache-2.0
# Diagnostic only. Try routing the single incomplete connection on a copy.
if {$argc != 2} {error "expected post_route.dcp and new folder"}
lassign $argv input output
if {[file exists $output]} {error "use a fresh directory"}
file mkdir $output
set_param general.maxThreads 2
open_checkpoint $input
set target [get_nets {u_top/core/client/u_net_bufg[213]}]
if {[llength $target] != 1} {error "missing net"}
puts "Before: [get_property ROUTE_STATUS $target]"
foreach pin [get_pins -of_objects $target -leaf] {
    puts "Connection $pin [get_property LOC [get_cells -of_objects $pin]] [get_property BEL [get_cells -of_objects $pin]]"
}
route_design -unroute -nets $target
route_design -nets $target
puts "After: [get_property ROUTE_STATUS $target]"
report_route_status -file $output/route_status.rpt
report_utilization -file $output/utilization.rpt
report_drc -ruledeck bitstream_checks -file $output/bitstream_checks.rpt
report_timing_summary -delay_type min_max -report_unconstrained -file $output/timing_hold50.rpt
close_design
