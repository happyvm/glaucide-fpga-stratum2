# SPDX-License-Identifier: Apache-2.0
# Compare the same register families even if the global worst path changes.
# Usage: vivado -mode batch -source report_resets.tcl -tclargs post_route.dcp reports
if {$argc != 2} { error "expected a routed checkpoint and a report directory" }
lassign $argv checkpoint directory
file mkdir $directory
open_checkpoint $checkpoint
set rows [list "domain,drivers,loads,peak_loads,setup_ns,hold_ns"]
foreach {domain pattern} {
    sys  reset_sys_q_reg*
    net  reset_net_q_reg*
    sync reset_sync_q_reg*
    root startup_hold_reg*
} {
    set cells [get_cells -quiet -hierarchical -filter "IS_SEQUENTIAL && NAME =~ u_reset/$pattern"]
    if {![llength $cells]} {
        if {$domain in {net sync} && ![llength [get_clocks -quiet clkout2_net]]} { continue }
        error "no reset registers matching u_reset/$pattern"
    }
    # Count primitive input pins, not hierarchy crossings or occupied sites.
    set pins [get_pins -of_objects $cells -filter {REF_PIN_NAME == Q}]
    set total 0
    set peak 0
    foreach net [get_nets -of_objects $pins] {
        set loads [llength [get_pins -leaf -of_objects $net -filter {DIRECTION == IN}]]
        incr total $loads
        if {$loads > $peak} {set peak $loads}
    }
    set row [list $domain [llength $cells] $total $peak]
    foreach type {max min} {
        set worst [get_timing_paths -from $cells -delay_type $type -max_paths 1]
        if {![llength $worst]} {error "missing $type path for $domain"}
        lappend row [get_property SLACK $worst]
    }
    lappend rows [join $row ,]
    report_timing -from $cells -delay_type min_max -max_paths 3 \
        -file [file join $directory reset_${domain}.rpt]
}
set fd [open [file join $directory resets.csv] w]
puts $fd [join $rows "\n"]
close $fd
close_design
