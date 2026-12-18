# SPDX-License-Identifier: Apache-2.0
# Compare the same register families before and after splitting the TX cookie.
# Usage: vivado -mode batch -source report_ipv4_tx.tcl -tclargs post_route.dcp reports
if {$argc != 2} { error "expected a routed checkpoint and a report directory" }
lassign $argv checkpoint directory
file mkdir $directory
open_checkpoint $checkpoint

proc core_registers {patterns} {
    set filters {}
    foreach pattern $patterns {
        lappend filters "NAME =~ u_top/core/$pattern"
    }
    # Keep a Vivado collection so timing commands never reinterpret bus
    # indices as search patterns.
    set cells [get_cells -quiet -hierarchical -filter "IS_SEQUENTIAL && ([join $filters { || }])"]
    if {![llength $cells]} { error "missing register family $patterns" }
    return $cells
}

set ip [core_registers {ipv4_rx/h_chan/head_reg*}]
set desc [core_registers {v4m_chan/head_reg*}]
set tx [core_registers {tx_path/store/wptr_reg*}]
set cookie [core_registers {
    tx_path/store/cookie_reg*
    tx_path/store/cookie_hi_reg*
    tx_path/store/cookie_mid_reg*
    tx_path/store/cookie_lo_reg*
}]
if {[llength $cookie] < 64} { error "incomplete TX cookie register set" }

foreach {name endpoints} [list ipv4 [list -from $ip -to $desc] \
                              cookie [list -to $cookie] wptr [list -from $tx]] {
    set worst [get_timing_paths {*}$endpoints -delay_type max -max_paths 1]
    if {![llength $worst]} { error "no setup path for $name" }
    puts "$name setup slack (ns): [get_property SLACK $worst]"
    # A shared min_max limit can return only hold paths.
    set report [file join $directory ${name}.rpt]
    report_timing {*}$endpoints -delay_type max -max_paths 3 -file $report
    report_timing {*}$endpoints -delay_type min -max_paths 3 -file $report -append
}
set direct [get_timing_paths -quiet -from $tx -to $cookie -max_paths 1]
puts "Direct path from TX write pointer to cookie: [expr {[llength $direct] > 0}]"
close_design
