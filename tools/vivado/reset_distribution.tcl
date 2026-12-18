# SPDX-License-Identifier: Apache-2.0
# Apply after synthesis, before writing the checkpoint used by sweeps.
# Leave the startup counter and all synchronizer registers untouched.
proc distribute_board_resets {} {
    foreach {domain limit} {sys 64 net 128} {
        set reg u_reset/reset_${domain}_q_reg
        set pin [get_pins -quiet $reg/Q]
        if {![llength $pin]} {
            # The single-clock wrapper leaves rst_net unconnected.
            if {$domain eq "net" && ![llength [get_clocks -quiet clkout2_net]]} { continue }
            puts "WARNING: no $reg/Q in this hierarchy, skipping reset replication"
            continue
        }
        set net [get_nets -of_objects $pin]
        set_property MAX_FANOUT_MODE CLOCK_REGION $net
        set_property FORCE_MAX_FANOUT $limit $net
        puts "Reset distribution: $reg drives $net, CLOCK_REGION, physical fanout target $limit"
    }
    # The registered hold signal has to reach every new leaf. Cluster its
    # drivers too, without adding a clock edge to any release path.
    if {[llength [get_clocks -quiet clkout2_net]]} {
        set pin [get_pins -quiet u_reset/startup_hold_reg/Q]
        if {[llength $pin]} {
            set rootnet [get_nets -of_objects $pin]
            set_property MAX_FANOUT_MODE CLOCK_REGION $rootnet
            puts "Reset distribution: startup_hold drives $rootnet, CLOCK_REGION"
        } else {
            puts "WARNING: no startup_hold register in this hierarchy, skipping root replication"
        }
    }
}
distribute_board_resets
