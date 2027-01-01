# SPDX-License-Identifier: Apache-2.0
# Reserve a contiguous strip of SLICE sites only. No fixed BEL, net or route.
if {$bottom ni {25 39}} {error "unknown placement envelope"}
set slices [get_sites SLICE_*]
set excluded {}
foreach site $slices {
    if {![regexp {^SLICE_X[0-9]+Y([0-9]+)$} $site -> row]} {error "unexpected slice name"}
    if {$row < $bottom} {lappend excluded $site}
}
set blocked [get_sites $excluded]
if {[llength $slices] != 15850 || [llength $blocked] != 82*$bottom ||
    [llength [filter $slices {PROHIBIT == 1}]] ||
    [llength [get_cells -quiet -hier -filter {IS_LOC_FIXED && LOC =~ SLICE_*}]]} {
    error "unexpected original floorplan"
}
set_property PROHIBIT true $blocked
set count [llength [filter $slices {PROHIBIT == 1}]]
if {$count != 82*$bottom} {error "slice restriction not applied"}
puts "Density floor Y$bottom: $count prohibited, [expr {15850-$count}] available"
