# SPDX-License-Identifier: Apache-2.0
set_param general.maxThreads 2
open_checkpoint [lindex $argv 0]
set sites [get_sites SLICE_*]
set fd [open grid.tsv {WRONLY CREAT EXCL}]
foreach name [get_property NAME $sites] type [get_property SITE_TYPE $sites] prohibited [get_property PROHIBIT $sites] {puts $fd "$name\t$type\t$prohibited"}
close $fd
puts "Fixed cells [llength [get_cells -quiet -hier -filter {IS_LOC_FIXED && LOC =~ SLICE_*}]]"
close_design
