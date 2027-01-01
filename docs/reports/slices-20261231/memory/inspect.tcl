# SPDX-License-Identifier: Apache-2.0
# Keep the tiny control-only hierarchies with fewer than 40 primitives.
if {$argc != 2} {error "expected post_route.dcp and fresh directory"}
lassign $argv input output
if {[file exists $output]} {error "report folder already exists"}
file mkdir $output
set_param general.maxThreads 2
open_checkpoint $input
report_utilization -hierarchical -hierarchical_depth 5 -hierarchical_min_primitive_count 0 \
    -file [file join $output hier.rpt]
set fd [open [file join $output timing.csv] {WRONLY CREAT EXCL}]
puts $fd "queue,setup_ns,hold_ns"
set regs [open [file join $output registers.txt] {WRONLY CREAT EXCL}]
foreach name {u6m open6m n6m s6m} {
    set cells [get_cells -hier -filter "IS_PRIMITIVE && NAME =~ u_top/core/${name}_chan/*"]
    if {![llength $cells]} {error "missing $name"}
    foreach cell [filter $cells {REF_NAME =~ FD*}] {
        puts $regs [get_property NAME $cell]
    }
    set pins [get_pins -of_objects $cells -filter {DIRECTION == OUT}]
    foreach mode {max min} {
        set path [get_timing_paths -through $pins -delay_type $mode -max_paths 1]
        if {[llength $path] != 1} {error "missing $mode path"}
        set slack($mode) [get_property SLACK $path]
    }
    puts $fd "$name,$slack(max),$slack(min)"
    flush $fd
}
close $fd
close $regs
close_design
