# SPDX-License-Identifier: Apache-2.0
# Inspect the three banks on saved checkpoints, using each original timing model.
if {$argc != 3} {error "expected original.dcp candidate.dcp new.csv"}
lassign $argv original candidate output
set_param general.maxThreads 2
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "variant,bank,registers,setup_ns,hold_ns"
foreach label {reference filter} dcp [list $original $candidate] {
    open_checkpoint $dcp
    set cells [get_cells -hier -filter {IS_PRIMITIVE && NAME =~ u_top/core/sync/engine/filter/* && REF_NAME =~ FD*}]
    foreach bank {macc jsum dv} {
        set regs [filter $cells "NAME =~ */${bank}_reg*"]
        set count [llength $regs]
        if {$label eq "filter" && $bank eq "jsum"} {
            if {$count != 0} {error "unexpected separate jsum"}
            puts $fd "$label,$bank,0,,"
            continue
        }
        if {$count != 80} {error "unexpected $bank width $count"}
        set pins [get_pins -of_objects $regs -filter {REF_PIN_NAME == D}]
        if {[llength $pins] != 80} {error "missing data pins"}
        foreach mode {max min} {
            set path [get_timing_paths -to $pins -delay_type $mode -max_paths 1]
            if {[llength $path] != 1} {error "missing $mode path"}
            set slack($mode) [get_property SLACK $path]
            if {$slack($mode) < 0} {error "timing failure $bank"}
        }
        puts $fd "$label,$bank,$count,$slack(max),$slack(min)"
    }
    close_design
}
close $fd
