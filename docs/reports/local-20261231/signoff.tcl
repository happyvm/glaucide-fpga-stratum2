# SPDX-License-Identifier: Apache-2.0
# Read-only post-route audit. All analysis changes are in memory.
set_param general.maxThreads 3
set out [lindex $argv 1]
if {[file exists $out]} {error "Use a fresh report directory"}
file mkdir $out
open_checkpoint [lindex $argv 0]
# Arty A7 E.0, Digilent schematic sheets 6 and 7 (P8 and VCCO_0).
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]
report_drc -ruledeck bitstream_checks -file $out/electrical.rpt
report_clocks -file $out/clocks.rpt
report_exceptions -file $out/exceptions.rpt
report_clock_interaction -file $out/interactions.rpt
report_timing_summary -delay_type min_max -report_unconstrained -max_paths 3 -file $out/base.rpt
write_xdc -force $out/routed.xdc
set table [open $out/dsp.tsv w]
puts $table "cell\tanalysis\tslack"
set dsps [get_cells -hier -filter {REF_NAME == DSP48E1}]
if {[llength $dsps] != 5} {error "DSP count"}
foreach cell [lsort $dsps] {
    foreach kind {min max} {
        set p [get_timing_paths -through [get_pins -of_objects [get_cells $cell] -filter {DIRECTION == OUT}] -delay_type $kind -max_paths 1]
        if {[llength $p] != 1} {error "missing $kind path for $cell"}
        puts $table "$cell\t$kind\t[get_property SLACK $p]"
    }
}
close $table
set table [open $out/io.tsv w]
puts $table "port\tanalysis\tfrom\tto\tdata\tslack"
foreach direction {rx tx} {
    if {$direction eq "rx"} {
        set ports [get_ports {eth_rx_dv eth_rx_er eth_rxd[*]}]
        set option -from
    } else {
        set ports [get_ports {eth_tx_en eth_txd[*]}]
        set option -to
    }
    foreach port $ports {
        foreach kind {min max} {
            set p [get_timing_paths $option $port -delay_type $kind -max_paths 1]
            if {[llength $p] != 1} {error "missing $kind path for $port"}
            puts $table "$port\t$kind\t[get_property STARTPOINT_PIN $p]\t[get_property ENDPOINT_PIN $p]\t[get_property DATAPATH_DELAY $p]\t[get_property SLACK $p]"
            report_timing -of_objects $p -file $out/io.rpt -append
        }
    }
}
close $table
set table [open $out/cross.tsv w]
puts $table "analysis\tsource\ttarget\tfrom\tto\tdata"
foreach kind {max min} {
    foreach p [get_timing_paths -user_ignored -max_paths 1000 -nworst 1 -delay_type $kind] {
        puts $table "$kind\t[get_property STARTPOINT_CLOCK $p]\t[get_property ENDPOINT_CLOCK $p]\t[get_property STARTPOINT_PIN $p]\t[get_property ENDPOINT_PIN $p]\t[get_property DATAPATH_DELAY $p]"
    }
}
close $table
foreach corner {Slow Fast} {
    set other [expr {$corner eq "Slow" ? "Fast" : "Slow"}]
    config_timing_corners -corner $other -delay_type none
    config_timing_corners -corner $corner -delay_type min_max
    report_timing_summary -delay_type min_max -max_paths 3 -file $out/$corner.rpt
    config_timing_corners -corner $other -delay_type min_max
}
write_bitstream $out/arty_sfd.bit
# Sensitivity check only, after writing the bitstream.
set inputs [get_ports {eth_rx_dv eth_rx_er eth_rxd[*]}]
set outputs [get_ports {eth_tx_en eth_txd[*]}]
set_input_delay -clock eth_rx_clk -min 9.000 $inputs
set_input_delay -clock eth_rx_clk -max 31.000 $inputs
set_output_delay -clock eth_tx_clk -min -1.000 $outputs
set_output_delay -clock eth_tx_clk -max 11.000 $outputs
report_timing_summary -delay_type min_max -max_paths 3 -file $out/stress.rpt
report_timing -from $inputs -delay_type min_max -max_paths 6 -file $out/rx.rpt
report_timing -to $outputs -delay_type min_max -max_paths 5 -file $out/tx.rpt
close_design
