# SPDX-License-Identifier: Apache-2.0
# Include nested channel instances even when sites.tsv aggregates them into their parent.
if {$argc != 2} {error "expected post_route.dcp and new registers.tsv"}
lassign $argv input output
set_param general.maxThreads 2
open_checkpoint $input
set cells [get_cells -hier -filter {NAME =~ u_top/core/*_chan/* && REF_NAME =~ FD*}]
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "name\tsite\tbel"
foreach name [get_property NAME $cells] loc [get_property LOC $cells] bel [get_property BEL $cells] {
    if {![string match SLICE_* $loc] || ![string match *FF $bel]} {error "unplaced register"}
    puts $fd "$name\t$loc\t$bel"
}
close $fd
puts "Exported [llength $cells] channel registers"
close_design
