# SPDX-License-Identifier: Apache-2.0
# Read only the saved implementations. Inspect setup and hold for data
# captured by the two accumulator banks and the clustering maximum.
if {$argc == 3} {
    lassign $argv original candidate output
    set labels {area shared}
    set designs [list $original $candidate]
    set banks {acc jj maxs}
    set widths {70 95 70}
} elseif {$argc == 4} {
    lassign $argv baseline rem square output
    set labels {shared rem square}
    set designs [list $baseline $rem $square]
    set banks {dr sr maxs sq}
    # The two highest bits of sr are shifted out before its first use.
    set widths {34 37 70 68}
} else {
    error "expected original.dcp candidate.dcp new.csv or shared.dcp rem.dcp square.dcp new.csv"
}
set_param general.maxThreads 2
set fd [open $output {WRONLY CREAT EXCL}]
puts $fd "variant,bank,registers,analysis,slack_ns,levels"
foreach label $labels dcp $designs {
    open_checkpoint $dcp
    set cells [get_cells -hier -filter {NAME =~ u_top/core/sync/engine/selection/* && REF_NAME =~ FD*}]
    foreach bank $banks width $widths {
        set regs [filter $cells "NAME =~ */${bank}_reg*"]
        set count [llength $regs]
        puts "$label $bank $count"
        if {($label eq "shared" && $bank eq "acc") ||
            ($label eq "rem" && $bank eq "dr") ||
            ($label eq "square" && $bank eq "sq")} {
            if {$count != 0} {error "unexpected separate $bank"}
            continue
        }
        if {$count != $width} {error "unexpected $bank width $count"}
        set pins [get_pins -of_objects $regs -filter {REF_PIN_NAME == D}]
        if {[llength $pins] != $width} {error "missing data pins"}
        foreach mode {max min} {
            set path [get_timing_paths -to $pins -delay_type $mode -max_paths 1]
            if {[llength $path] != 1} {error "missing $mode path"}
            set slack [get_property SLACK $path]
            if {$slack < 0} {error "timing failure $bank"}
            puts $fd "$label,$bank,$count,$mode,$slack,[get_property LOGIC_LEVELS $path]"
        }
    }
    close_design
}
close $fd
