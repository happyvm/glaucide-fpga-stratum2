# SPDX-License-Identifier: Apache-2.0
# Physical occupancy only. Do not export INIT values or internal net names.
if {$argc != 2} {error "expected post_route.dcp and fresh destination"}
lassign $argv input output
if {[file exists $output]} {error "output already exists"}
set_param general.maxThreads 2
open_checkpoint $input
set cells [get_cells -hier -filter {IS_PRIMITIVE && LOC =~ SLICE_*}]
set fd [open $output w]
puts $fd "site\tbel\towner"
foreach site [get_property LOC $cells] bel [get_property BEL $cells] name [get_property NAME $cells] {
    if {![regexp {^SLICE_X[0-9]+Y[0-9]+$} $site] || $bel eq ""} {error "unplaced cell"}
    if {[regexp {^u_top/core/([^/]+)/} $name -> top]} {
        set owner $top
        if {[regexp {^u_top/core/sync/engine/([^/]+)/} $name -> unit]} {
            set owner sync/$unit
        }
    } else {
        set owner other
    }
    puts $fd "$site\t$bel\t$owner"
}
close $fd
puts "Exported [llength $cells] slice primitives"
close_design
