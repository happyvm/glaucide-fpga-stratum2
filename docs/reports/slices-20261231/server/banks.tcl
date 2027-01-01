# SPDX-License-Identifier: Apache-2.0
# Inspect FF locations and worst paths into each response bank after routing.
if {$argc != 4} {error "expected reference.dcp writes.dcp shared.dcp new.csv"}
lassign $argv original writes shared output
set_param general.maxThreads 2
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "variant,bank,registers,sites,setup_ns,hold_ns"
foreach label {reference writes shared} dcp [list $original $writes $shared] {
    open_checkpoint $dcp
    set cells [get_cells -hier -filter {NAME =~ u_top/core/server/* && REF_NAME =~ FD*}]
    foreach bank {ra rb rc cmac_a cmac_b cmac_c} {
        set regs [filter $cells "NAME =~ */${bank}_reg*"]
        set count [llength $regs]
        if {$label eq "shared" && $bank in {ra rb rc}} {
            if {$count != 0} {error "unexpected FF: $bank"}
            puts $fd "$label,$bank,0,0,,"
            continue
        }
        if {!$count} {error "missing $bank"}
        set sites [llength [lsort -unique [get_property LOC $regs]]]
        set pins [get_pins -of_objects $regs -filter {REF_PIN_NAME == D}]
        if {[llength $pins] != $count} {error "missing data pins"}
        foreach mode {max min} {
            set path [get_timing_paths -to $pins -delay_type $mode -max_paths 1]
            if {[llength $path] != 1} {error "missing $mode path"}
            set slack($mode) [get_property SLACK $path]
            if {$slack($mode) < 0} {error "timing failure $bank"}
        }
        puts $fd "$label,$bank,$count,$sites,$slack(max),$slack(min)"
    }
    flush $fd
    close_design
}
close $fd
