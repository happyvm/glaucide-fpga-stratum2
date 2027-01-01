# SPDX-License-Identifier: Apache-2.0
if {$argc != 2} {error "expected post_route.dcp and fresh report path"}
lassign $argv input output
if {[file exists $output]} {error "report exists"}
set_param general.maxThreads 2
open_checkpoint $input
report_control_sets -verbose -file $output
close_design
