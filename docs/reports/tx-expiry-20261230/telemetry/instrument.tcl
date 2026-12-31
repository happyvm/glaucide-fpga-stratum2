# SPDX-License-Identifier: Apache-2.0
# Run with tclsh. Stop after the actual source generator, before Vivado.
proc set_param {args} {}
proc read_verilog {sources} {
    foreach path $sources {
        if {![file isfile $path]} {error "missing source $path"}
        puts $path
    }
    exit 0
}
source tools/vivado/bringup_debug.tcl
error "generator did not reach read_verilog"
