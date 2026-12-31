# SPDX-License-Identifier: Apache-2.0
# Measure the four pairs identified in the post-route methodology report.
set_param general.maxThreads 2
open_checkpoint [lindex $argv 0]
set out [lindex $argv 1]
if {[file exists $out]} {error "Use a fresh destination"}
file mkdir $out
set table [open $out/gray.tsv w]
puts $table "bit\tfirst\tsecond\tclock\tanalysis\tdata_ns\tslack_ns"
foreach i {0 1 2 3} {
    foreach stage {1 2} {
        set name [format {u_top/core/command_cross/rgray_w%d_reg[%d]} $stage $i]
        set reg($stage) [get_cells $name]
        if {[llength $reg($stage)] != 1 || ![get_property ASYNC_REG $reg($stage)]} {
            error "Not a synchronizer: $name"
        }
        set clk [get_clocks -of_objects [get_pins $name/C]]
        if {$clk ne "clkout1_25"} {error "Unexpected clock: $name $clk"}
        set site($stage) [get_property LOC $reg($stage)]
    }
    set data [get_pins -of_objects $reg(2) -filter {REF_PIN_NAME == D}]
    set q [get_pins -of_objects $reg(1) -filter {REF_PIN_NAME == Q}]
    set loads [get_pins -leaf -of_objects [get_nets -segments -of_objects $q] -filter {DIRECTION == IN}]
    if {[llength $loads] != 1 || $loads ne $data} {error "Unexpected fanout: $q -> $loads"}
    foreach kind {min max} {
        set path [get_timing_paths -from $reg(1) -to $data -delay_type $kind -max_paths 1]
        if {[llength $path] != 1 || [get_property LOGIC_LEVELS $path] != 0 ||
            [get_property SLACK $path] < 0} {error "Unexpected $kind timing: $q"}
        report_timing -of_objects $path -file $out/bit${i}_$kind.rpt
        puts $table "$i\t$site(1)\t$site(2)\t$clk\t$kind\t[get_property DATAPATH_DELAY $path]\t[get_property SLACK $path]"
    }
}
close $table
close_design
