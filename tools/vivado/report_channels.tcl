# SPDX-License-Identifier: Apache-2.0
# Physical occupancy of the surviving registered channel hierarchies.
# Usage: vivado -mode batch -source report_channels.tcl -tclargs post_route.dcp reports
if {$argc != 2} { error "expected a routed checkpoint and a report directory" }
lassign $argv checkpoint directory
file mkdir $directory
open_checkpoint $checkpoint

set channels [get_cells -quiet -hierarchical -filter {REF_NAME =~ arty_top_txhdl_chan*}]
if {![llength $channels]} { error "no channel hierarchies found" }
set instances [dict create]
foreach name [get_property NAME $channels] {
    dict set instances $name 1
}

# Collect all placed primitives, including non-channel logic in shared slices.
# A5LUT and A6LUT are the same physical LUT. Count that site/letter once.
set cells [get_cells -quiet -hierarchical -filter {IS_PRIMITIVE}]
set sites [dict create]
set other [dict create]
set luts [dict create]
set ffs 0
set used [dict create]
foreach name [get_property NAME $cells] loc [get_property LOC $cells] bel [get_property BEL $cells] {
    if {![string match SLICE_* $loc]} { continue }
    set parent [string range $name 0 [expr {[string last / $name] - 1}]]
    if {![dict exists $instances $parent]} {
        dict set other $loc 1
        continue
    }
    dict set sites $loc 1
    dict set used $parent 1
    if {[regexp {([A-D])[56]LUT$} $bel -> letter]} {
        dict set luts $loc/$letter 1
    } elseif {[string match *FF $bel]} {
        incr ffs
    }
}
if {![dict size $luts] || !$ffs} { error "expected placed channel LUTs and registers" }
set shared 0
foreach loc [dict keys $sites] {
    if {[dict exists $other $loc]} { incr shared }
}
set inclusive [dict size $sites]
set exclusive [expr {$inclusive - $shared}]
set counts [list [dict size $used] [dict size $luts] $ffs $inclusive $exclusive $shared]
set fd [open [file join $directory channels.csv] w]
puts $fd "channels,lut_sites,registers,slices,exclusive_slices,shared_slices"
puts $fd [join $counts ,]
close $fd
puts "Channel occupancy: [join $counts ,]"
close_design
