# SPDX-License-Identifier: Apache-2.0
# Isolated comparison on a copy of the area design in memory.
if {$reset_trial ni {net256 net512 sys128 region force128 force512 net_auto sys_auto root_auto all_auto}} {error "unknown reset experiment"}
foreach {domain nominal} {sys 64 net 128} {
    set driver [get_pins u_reset/reset_${domain}_q_reg/Q]
    set wire [get_nets -of_objects $driver]
    if {[llength $driver] != 1 || [llength $wire] != 1 ||
        [string toupper [get_property MAX_FANOUT_MODE $wire]] ne "CLOCK_REGION" ||
        [get_property FORCE_MAX_FANOUT $wire] != $nominal} {
        error "unexpected original distribution for $domain"
    }
    set target $nominal
    set mode CLOCK_REGION
    if {($domain eq "net" && $reset_trial in {net_auto sys_auto root_auto all_auto}) ||
        ($domain eq "sys" && $reset_trial in {sys_auto all_auto})} {
        reset_property FORCE_MAX_FANOUT $wire
        reset_property MAX_FANOUT_MODE $wire
        set target ""
        set mode ""
    } elseif {$reset_trial eq "region" && $domain eq "net"} {
        reset_property FORCE_MAX_FANOUT $wire
        set target ""
    } elseif {$domain eq "net" && [string match "force*" $reset_trial]} {
        reset_property MAX_FANOUT_MODE $wire
        set mode ""
        set target [string range $reset_trial 5 end]
        set_property FORCE_MAX_FANOUT $target $wire
    } elseif {[string match "$domain*" $reset_trial]} {
        set target [string range $reset_trial 3 end]
        set_property FORCE_MAX_FANOUT $target $wire
    }
    if {[get_property FORCE_MAX_FANOUT $wire] ne $target ||
        [string toupper [get_property MAX_FANOUT_MODE $wire]] ne $mode} {
        error "fanout not applied"
    }
    puts "Reset experiment $domain $nominal -> $target on $wire mode=$mode"
}

# All four automatic profiles start with the same startup distribution.
if {$reset_trial in {net_auto sys_auto root_auto all_auto}} {
    set driver [get_pins u_reset/startup_hold_reg/Q]
    set wire [get_nets -of_objects $driver]
    if {[llength $driver] != 1 || [llength $wire] != 1 ||
        [string toupper [get_property MAX_FANOUT_MODE $wire]] ne "CLOCK_REGION" ||
        [get_property FORCE_MAX_FANOUT $wire] ne ""} {
        error "unexpected original distribution for startup_hold"
    }
    set mode CLOCK_REGION
    if {$reset_trial in {root_auto all_auto}} {
        reset_property MAX_FANOUT_MODE $wire
        set mode ""
    }
    if {[string toupper [get_property MAX_FANOUT_MODE $wire]] ne $mode} {
        error "startup distribution not applied"
    }
    puts "Reset experiment root on $wire mode=$mode"
}
