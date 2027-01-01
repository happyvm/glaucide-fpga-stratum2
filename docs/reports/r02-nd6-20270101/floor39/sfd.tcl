# SPDX-License-Identifier: Apache-2.0
# Read a routed DCP. The asynchronous MAC input is covered by cross.tsv.
# Here only the intra-SYS, related SYS/NET and intra-NET paths are timed.
if {$argc != 3} {error "expected post_route.dcp, new output directory and baseline or nd6"}
lassign $argv input output profile
if {$profile ni {baseline nd6} || [file exists $output]} {error "invalid arguments"}
file mkdir $output
set_param general.maxThreads 2
open_checkpoint $input

proc stage {name clock async} {
    set cell [get_cells -quiet $name]
    if {[llength $cell] != 1 || ($async && ![get_property ASYNC_REG $cell])} {
        error "unexpected register: $name"
    }
    set c [get_clocks -of_objects [get_pins $name/C]]
    if {$c ne $clock} {error "unexpected clock: $name $c"}
    return $cell
}
proc link {fd label src dst single} {
    set q [get_pins $src/Q]
    set d [get_pins $dst/D]
    set pins [get_pins -leaf -of_objects [get_nets -segments -of_objects $q] -filter {DIRECTION == IN}]
    if {[lsearch -exact $pins $d] < 0 || ($single && [llength $pins] != 1)} {
        error "unexpected destination or fanout: $src -> $pins"
    }
    foreach mode {min max} {
        set path [get_timing_paths -from $src -to $d -delay_type $mode -max_paths 1]
        if {[llength $path] != 1 || [get_property LOGIC_LEVELS $path] != 0} {
            error "expected one direct timing path: $src -> $dst"
        }
        set slack [get_property SLACK $path]
        puts $fd [join [list $label $mode [get_property LOC $src] [get_property LOC $dst]             [llength $pins] [get_property DATAPATH_DELAY $path] $slack] ","]
        if {$slack < 0} {error "negative slack: $src -> $dst"}
    }
}
set store u_top/core/tx_path/store
set icmp u_top/core/icmp6
set fd [open [file join $output sfd.csv] w]
puts $fd "link,analysis,source_site,target_site,loads,data_ns,slack_ns"
set a [stage $store/sf1_reg clkout0_sys 1]
set b [stage $store/sf2_reg clkout0_sys 1]
link $fd sys $a $b 1
if {$profile eq "nd6"} {
    set toggle [stage $store/nd_toggle_reg clkout0_sys 0]
    set first [stage $icmp/sfd1_reg clkout2_net 1]
    set second [stage $icmp/sfd2_reg clkout2_net 1]
    link $fd sys_net $toggle $first 0
    link $fd net $first $second 1
}
close $fd

set fd [open [file join $output state.csv] w]
puts $fd "block,register,flops"
foreach {block name} {
    tx_path/store nd_header tx_path/store nd_type tx_path/store nd_toggle
    icmp6 sfd1 icmp6 sfd2 icmp6 sfd_seen icmp6 in_flight icmp6 attempts
    client nd_active client nd_held client nd_waiters client nd_prior
} {
    set pattern "u_top/core/$block/${name}_reg*"
    set ff [get_cells -quiet -hierarchical -filter "NAME =~ $pattern && REF_NAME =~ FD*"]
    puts $fd "$block,$name,[llength $ff]"
}
close $fd
close_design
