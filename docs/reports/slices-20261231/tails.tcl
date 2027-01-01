# SPDX-License-Identifier: Apache-2.0
# Aggregate physical counts only. No net names or payloads are exported.
if {$argc != 2} {error "expected post_route.dcp and fresh destination"}
lassign $argv input output
if {[file exists $output]} {error "output already exists"}
set_param general.maxThreads 2
open_checkpoint $input
foreach site [get_property LOC [get_cells -hier -filter {IS_PRIMITIVE && LOC =~ SLICE_*}]] {
    dict incr total $site
}
set rows [list unit,head_ff,tail_ff,flag_ff,tail_sites,only_tail_sites,only_tail_ff,port_ff]
foreach unit {u6m open6m n6m s6m sync/engine/st n4m c4m c6m cm} {
    set base u_top/core/${unit}_chan
    set regs [get_cells -hier -filter "IS_PRIMITIVE && NAME =~ $base/* && REF_NAME =~ FD*"]
    set tails {}
    set head {}
    set tail {}
    set flags 0
    set ports 0
    foreach name [get_property NAME $regs] site [get_property LOC $regs] {
        if {[regexp {/(head|tail)_reg\[([0-9]+)\]$} $name -> side bit]} {
            lappend $side $bit
            if {$side eq "tail"} {dict incr tails $site}
            if {$unit in {n4m n6m c4m c6m cm} && $bit >= 139 && $bit < 171} {incr ports}
        } elseif {[regexp {/(head|tail)_v_reg(_inv)?$} $name]} {
            incr flags
        } else {error "unknown register in $unit"}
    }
    if {$flags != 2 || [lsort -integer $head] ne [lsort -integer $tail]} {error "unexpected FIFO $unit"}
    if {$unit eq "sync/engine/st"} {
        for {set i 0} {$i < 453} {incr i} {
            if {($i in $head) != ($i < 278 || $i > 305)} {error "unexpected PeerStat field"}
        }
    }
    set only 0
    set ff 0
    dict for {site count} $tails {
        if {[dict get $total $site] == $count} {incr only; incr ff $count}
    }
    lappend rows [join [list $unit [llength $head] [llength $tail] $flags [dict size $tails] $only $ff $ports] ,]
}
set f [open $output {WRONLY CREAT EXCL}]
puts $f [join $rows "\n"]
close $f
close_design
