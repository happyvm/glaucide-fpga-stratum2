# SPDX-License-Identifier: Apache-2.0
# Read-only post-route inspection. Never save the in-memory skew constraints.
if {$argc != 2} {error "expected post_route.dcp and destination directory"}
set reports [file normalize [lindex $argv 1]]
file mkdir $reports
set_param general.maxThreads 2
open_checkpoint [lindex $argv 0]
report_exceptions -summary -file [file join $reports exceptions.rpt]
report_exceptions -ignored -file [file join $reports ignored.rpt]
report_methodology -file [file join $reports methodology.rpt]
check_timing -verbose -file [file join $reports check.rpt]

proc path_report {name source dest {async 0}} {
    global reports
    set all_sources [expr {$name eq "all_t3" || ($name eq "metadata" && [info exists ::single_rm])}]
    if {![llength $dest] || (!$all_sources && ![llength $source])} {
        error "Missing routed registers for $name"
    }
    set data [get_pins -of_objects $dest -filter {REF_PIN_NAME == D}]
    if {[llength $data] != [llength $dest]} {error "Data pin mismatch for $name"}
    set opts {}
    if {$async} {lappend opts -user_ignored}
    foreach kind {max min} {
        set parameters [list -to $data -max_paths [llength $data] -nworst 1 -delay_type $kind]
        if {[llength $source]} {lappend parameters -from $source}
        set paths [get_timing_paths {*}$parameters {*}$opts]
        puts "Paths $name $kind [llength $paths]"
        if {![llength $paths]} {error "No path for $name $kind"}
        if {$async} {
            set want [expr {$name eq "commit" ? 11 : 1}]
            set pins [lsort -unique [get_property ENDPOINT_PIN $paths]]
            if {[llength $pins] != $want || [llength $source] != $want ||
                [llength $dest] != $want || [llength [lsearch -all -glob $pins */D]] != $want} {
                error "Expected $want distinct data paths for $name $kind"
            }
        }
        report_timing -of_objects $paths -file [file join $reports ${name}_${kind}.rpt]
        set out [open [file join $reports ${name}_${kind}.tsv] w]
        puts $out "from\tto\tdata_ns\tslack_ns"
        foreach p $paths {
            puts $out "[get_property STARTPOINT_PIN $p]\t[get_property ENDPOINT_PIN $p]\t[get_property DATAPATH_DELAY $p]\t[get_property SLACK $p]"
        }
        close $out
    }
}
set t3 [get_cells -hier -regexp {.*server/t3p_reg\[[0-9]+\]}]
set latency [get_cells -hier -regexp {.*lat/remaining_reg\[[0-9]+\]}]
path_report all_t3 {} $t3
path_report estimate $latency $t3
set fcs [get_cells -hier -regexp {.*eth_tx/fcs/st_reg\[[0-9]+\]}]
path_report fcs $fcs $t3
set tail [get_cells -quiet -hier -regexp {.*rm_chan/tail_reg\[[0-9]+\]}]
set head [get_cells -hier -regexp {.*rm_chan/head_reg\[[0-9]+\]}]
if {[info exists ::single_rm] && ([llength $tail] || [llength $head] != 195)} {
    error "expected one 195-bit metadata stage"
}
path_report metadata $tail $head
foreach domain {lock rx tx} {
    set pending [get_cells [format {u_reset/u_%s/pending_reg[1]} $domain]]
    set release [get_cells [format {u_reset/u_%s/local_reset_reg[0]} $domain]]
    path_report reset_$domain $pending $release
}
set published [get_cells -hier -regexp {.*tx_path/store/cx_reg\[[0-9]+\]}]
set captured [get_cells -hier -regexp {.*tx_path/store/cpt_reg\[[0-9]+\]}]
path_report commit $published $captured 1
foreach {name start end} {
    clock lat/phase lat/sample
    sfd tx_path/store/t_sfd tx_path/store/sf1
    expire tx_path/store/expire tx_path/store/cancel1
    request tx_path/store/hreq tx_path/store/hq1
} {
    set src [get_cells -quiet u_top/core/${start}_reg]
    set dst [get_cells -quiet u_top/core/${end}_reg]
    path_report $name $src $dst 1
}
# Only the asynchronous MII pointer buses and the two-bit TX phase
# counter are in scope. The other FIFO clocks are related by the MMCM.
set targets {
    rx_path/cred/rgray_w1 3
    rx_path/cred/wgray_r1 3
    rx_path/ev/rgray_w1 3
    rx_path/ev/wgray_r1 3
    rx_path/data/rgray_w1 12
    rx_path/data/wgray_r1 12
    tx_path/store/rg1 11
    tx_path/store/phase1 2
}
set_bus_skew -from $published -to $captured 10.000
set summary [open [file join $reports buses.tsv] w]
puts $summary "bus\twidth"
puts $summary "commit\t[llength $captured]"
foreach {group width} $targets {
    set pattern [format {u_top/core/%s_reg\[[0-9]+\]} $group]
    set dst [get_cells -hier -regexp -filter {ASYNC_REG == TRUE} $pattern]
    set pins [get_pins -of_objects $dst -filter {REF_PIN_NAME == D}]
    set src [all_fanin -flat -startpoints_only -only_cells -to $pins]
    if {[llength $dst] != $width || [llength $src] != $width} {
        error "Unexpected bus cardinality for $group"
    }
    puts $summary "$group\t[llength $dst]"
    set_bus_skew -from $src -to $dst 10.000
}
# Also compare data with its toggle, and the sampled phase with the SFD event.
set base u_top/core/tx_path/store
set requests [get_cells $base/hreq_reg]
set stage [get_cells $base/hq1_reg]
set_bus_skew -from [concat $published $requests] -to [concat $captured $stage] 10.000
puts $summary "commit+hreq\t12"
set counter [get_cells -hier -regexp {.*tx_path/store/phase_reg\[[01]\]}]
set sample [get_cells -hier -regexp {.*tx_path/store/phase1_reg\[[01]\]}]
if {[llength $counter] != 2 || [llength $sample] != 2} {error "Missing phase bits"}
set_bus_skew -from [concat $counter [get_cells $base/t_sfd_reg]] \
    -to [concat $sample [get_cells $base/sf1_reg]] 10.000
puts $summary "phase+sfd\t3"
close $summary
report_bus_skew -delay_type min_max -max_paths 12 -file [file join $reports buses.rpt]
close_design
