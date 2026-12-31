# SPDX-License-Identifier: Apache-2.0
# Use the normal SFD implementation flow. Add the Gray estimates only
# after the tcl script has written the routed checkpoint and bitstream.
set audit_dir [file dirname [file normalize [info script]]]
set ::env(GLAUCIDE_SERIAL_SYNTH) 1
source [file normalize [file join $audit_dir ../../../tools/vivado/bringup_debug.tcl]]
source [file join $audit_dir gray.tcl]
