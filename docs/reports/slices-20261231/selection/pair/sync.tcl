# SPDX-License-Identifier: Apache-2.0
# Inspect the three additional request/acknowledgement pairs on a routed DCP.
if {$argc != 2} {error "expected post_route.dcp and new sync.tsv"}
lassign $argv input output
set_param general.maxThreads 2
open_checkpoint $input
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "pair\tfirst\tsecond\tclock\tanalysis\tdata_ns\tslack_ns"
foreach pair {misses/req samples/req status_cross/ack} {
    foreach i {1 2} {
        set name u_top/core/sync/${pair}${i}_reg
        set ff($i) [get_cells $name]
        if {[llength $ff($i)] != 1 || ![get_property ASYNC_REG $ff($i)]} {
            error "Not a synchronizer: $name"
        }
        set clk [get_clocks -of_objects [get_pins $name/C]]
        if {$clk ne "clkout1_25"} {error "Unexpected clock: $name $clk"}
        set site($i) [get_property LOC $ff($i)]
    }
    set q [get_pins -of_objects $ff(1) -filter {REF_PIN_NAME == Q}]
    set d [get_pins -of_objects $ff(2) -filter {REF_PIN_NAME == D}]
    set loads [get_pins -leaf -of_objects [get_nets -segments -of_objects $q] -filter {DIRECTION == IN}]
    if {[llength $loads] != 1 || $loads ne $d} {error "Unexpected fanout: $q -> $loads"}
    foreach mode {min max} {
        set path [get_timing_paths -from $ff(1) -to $d -delay_type $mode -max_paths 1]
        if {[llength $path] != 1 || [get_property LOGIC_LEVELS $path] != 0 ||
            [get_property SLACK $path] < 0} {error "Unexpected timing: $q"}
        puts $fd "$pair\t$site(1)\t$site(2)\t$clk\t$mode\t[get_property DATAPATH_DELAY $path]\t[get_property SLACK $path]"
    }
}
close $fd
close_design
