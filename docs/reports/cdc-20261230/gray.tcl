# SPDX-License-Identifier: Apache-2.0
# Diagnostic only. Source on an open post_route.dcp, after normal reports.
# Do not save this altered in-memory design or use it for implementation.
if {![info exists reports]} {
    error "Set reports to the destination directory first"
}
file mkdir $reports
report_cdc -details -file [file join $reports cdc_details.rpt]
set log [open [file join $reports gray_registers.tsv] w]
puts $log "name\tclock\tlocation"
set buses [dict create]
foreach ff [get_cells -hier -filter {ASYNC_REG == TRUE}] {
    set n [get_property NAME $ff]
    set clk [get_clocks -quiet -of_objects [get_pins -quiet -of_objects $ff -filter {REF_PIN_NAME == C}]]
    puts $log "$n\t$clk\t[get_property LOC $ff]"
    if {[regexp {^(.*(rgray_w1|wgray_r1|rg1)_reg)\[[0-9]+\]$} $n all group]} {
        dict lappend buses $group $n
    }
}
close $log
set widths {}
dict for {group names} $buses {
    if {[llength $names] < 11} {continue}
    set dst [get_cells $names]
    set pins [get_pins -of_objects $dst -filter {REF_PIN_NAME == D}]
    set src [all_fanin -flat -startpoints_only -only_cells -to $pins]
    set count [llength $names]
    if {[llength $dst] != $count || [llength $src] != $count} {
        error "Unexpected bus cardinality for $group"
    }
    puts "Gray probe $group ($count bits) from $src"
    # Diagnostic threshold: one cycle at the fastest internal frequency.
    set_bus_skew -from $src -to $dst 10.000
    lappend widths $count
}
if {[lsort -integer $widths] ne "11 12 12"} {
    error "Expected three MII Gray buses, got $widths"
}
report_bus_skew -file [file join $reports gray_skew.rpt]

# The barrier synchronizes release of the local acknowledgement clear.
# Collect both recovery and removal independently of the global WNS/WHS.
foreach domain {rx tx} {
    set clr [get_pins -quiet u_reset/u_${domain}_ack/seen_reg/CLR]
    if {[llength $clr] != 1} {
        puts "No unique acknowledgement clear for $domain"
        continue
    }
    foreach delay {max min} {
        report_timing -delay_type $delay -to $clr -max_paths 1 -file \
            [file join $reports ack_${domain}_${delay}.rpt]
    }
}
