# SPDX-License-Identifier: Apache-2.0
# Isolate memory inference for simulation against the vendor primitive models.
lassign $argv source variant width
if {$variant ni {distributed block banks} || $width ni {352 273 300 284}} {error "unexpected configuration"}
set_param general.maxThreads 2
set_param synth.maxThreads 1
read_verilog $source
synth_design -top metadata_$variant -generic W=$width -mode out_of_context -part xc7a100tcsg324-1
set primitive [expr {$variant eq "distributed" ? "RAM32M" : "RAMB*"}]
if {$variant eq "banks"} {
    set primitive FD*
    if {[llength [get_cells -quiet -hier -filter {REF_NAME =~ RAM* || REF_NAME =~ SRL*}]]} {
        error "unexpected RAM or SRL in register queue"
    }
}
set count [llength [get_cells -hier -filter "REF_NAME =~ $primitive"]]
if {$count == 0} {error "expected $primitive"}
if {$variant eq "banks"} {
    set names [get_property NAME [get_cells -hier -filter {REF_NAME =~ FD*}]]
    set fd [open registers.txt w]
    puts $fd [join $names "\n"]
    close $fd
    foreach bank {bank0 bank1} {
        for {set i 0} {$i < $width} {incr i} {
            set reg [format {%s_reg[%d]} $bank $i]
            if {$reg ni $names} {error "missing $reg"}
        }
    }
    set controls [lsearch -all -inline -not -regexp $names {^bank[01]_reg\[[0-9]+\]$}]
    puts "Controls $controls"
    if {[llength $controls] < 3} {error "missing controls"}
}
puts "Inferred $count $primitive"
write_verilog -mode funcsim mapped.v
