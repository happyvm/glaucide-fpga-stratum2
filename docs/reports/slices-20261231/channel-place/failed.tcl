# SPDX-License-Identifier: Apache-2.0
# Inspect a routed timing failure without generating an image.
if {$argc != 2} {error "expected post_route.dcp and new failure report"}
lassign $argv input output
set_param general.maxThreads 2
open_checkpoint $input
set paths [get_timing_paths -delay_type max -slack_lesser_than 0 -max_paths 100 -nworst 1]
if {![llength $paths]} {error "no setup failures"}
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "source\ttarget\tslack_ns"
foreach path $paths {
    puts $fd "[get_property STARTPOINT_PIN $path]\t[get_property ENDPOINT_PIN $path]\t[get_property SLACK $path]"
}
close $fd
close_design
