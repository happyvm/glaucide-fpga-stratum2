# SPDX-License-Identifier: Apache-2.0
# Group only data registers with identical control pins, without fixed locations.
proc group_channels {width} {
    global channel_groups
    set channel_groups {}
    foreach {bank count} {smp_chan 364 sync/a_chan 364 u6m_chan 352 sync/engine/st_chan 425 sync/engine/ss_chan 356} {
        set pattern "u_top/core/$bank/head_reg*"
        set cells [get_cells -hier -filter "REF_NAME == FDRE && NAME =~ $pattern"]
        set names [lsort -dictionary [get_property NAME $cells]]
        if {[llength $names] != $count} {error "expected $count registers in $bank, got [llength $names]"}
        foreach pin {C CE R} {
            set pins [get_pins -of_objects $cells -filter "REF_PIN_NAME == $pin"]
            set signals [lsort -unique [get_property NAME [get_nets -of_objects $pins]]]
            if {[llength $pins] != $count || [llength $signals] != 1} {error "$bank incompatible $pin"}
        }
        foreach prop {ASYNC_REG IS_LOC_FIXED IS_BEL_FIXED} {
            if {[llength [filter $cells "$prop == 1"]]} {error "protected cells in $bank"}
        }
        for {set i 0} {$i+$width <= $count} {incr i $width} {
            set id chan_group_[dict size $channel_groups]
            set members [lrange $names $i [expr {$i+$width-1}]]
            set pairs {}
            foreach cell $members {lappend pairs $cell X0Y0}
            create_macro $id
            update_macro $id $pairs
            dict set channel_groups $id $members
        }
        puts "Channel bank $bank count=$count groups=[expr {$count/$width}] width=$width"
    }
    puts "Channel macros [dict size $channel_groups] width=$width"
}
proc check_channels {width output} {
    global channel_groups
    set fd [open $output {WRONLY CREAT EXCL}]
    puts $fd "group\tbank\tfirst\tlast\twidth\tsite"
    dict for {id names} $channel_groups {
        set cells [get_cells $names]
        set sites [lsort -unique [get_property LOC $cells]]
        if {[llength $cells] != $width || [llength $sites] != 1 || ![string match SLICE_* $sites]} {
            error "group $id split or incomplete"
        }
        set bank [file dirname [lindex $names 0]]
        puts $fd "$id\t$bank\t[file tail [lindex $names 0]]\t[file tail [lindex $names end]]\t$width\t$sites"
    }
    close $fd
    puts "Verified [dict size $channel_groups] channel macros after routing"
}
