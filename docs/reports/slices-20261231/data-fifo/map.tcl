# SPDX-License-Identifier: Apache-2.0
# Functional mapping for local UNISIM simulations, without any board connection.
lassign $argv name
set_param general.maxThreads 2
set_param synth.maxThreads 1
read_verilog trial.v
synth_design -top $name -mode out_of_context -part xc7a100tcsg324-1
set blocks [get_cells -hier -filter {REF_NAME =~ RAMB*}]
set fd [open banks.csv {WRONLY CREAT EXCL}]
puts $fd "bank,primitive,mode_a,mode_b"
foreach bank $blocks {
    puts $fd "$bank,[get_property REF_NAME $bank],[get_property WRITE_MODE_A $bank],[get_property WRITE_MODE_B $bank]"
}
close $fd
write_verilog -mode funcsim mapped.v
