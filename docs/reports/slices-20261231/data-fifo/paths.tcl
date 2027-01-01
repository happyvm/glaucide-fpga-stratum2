# SPDX-License-Identifier: Apache-2.0
# Probe memory outputs on the unchanged routed checkpoint.
lassign $argv input output
set_param general.maxThreads 2
open_checkpoint $input
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "bank,bram36,bram18,setup_ns,hold_ns"
foreach bank {udp4_tx/mem udp6_tx/mem tx_path/store/cookies tx_path/store/targets tx_path/store/baseline} {
    set ram [get_cells -hier -filter "IS_PRIMITIVE && REF_NAME =~ RAM* && NAME =~ u_top/core/${bank}_reg*"]
    if {![llength $ram]} {error "missing $bank"}
    set out [get_pins -of_objects $ram -filter {DIRECTION == OUT}]
    foreach mode {max min} {
        set path [get_timing_paths -through $out -delay_type $mode -max_paths 1]
        if {[llength $path] != 1} {error "missing $mode path"}
        set slack($mode) [get_property SLACK $path]
        if {$slack($mode) < 0} {error "timing failure $bank"}
    }
    puts $fd "$bank,[llength [filter $ram {REF_NAME == RAMB36E1}]],[llength [filter $ram {REF_NAME == RAMB18E1}]],$slack(max),$slack(min)"
    flush $fd
}
close $fd
close_design
