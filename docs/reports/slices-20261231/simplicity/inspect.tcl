# SPDX-License-Identifier: Apache-2.0
set_param general.maxThreads 2
open_checkpoint [lindex $argv 0]
set out [open registers.tsv {WRONLY CREAT EXCL}]
puts $out "name\tprimitive\tsite"
foreach inst {sync/engine/selection sync/engine/filter sync/engine/st_chan udp4_tx udp6_tx} {
  foreach cell [get_cells -hier -filter "IS_PRIMITIVE && NAME =~ u_top/core/$inst/* && (REF_NAME =~ FD* || REF_NAME =~ RAM*)"] {
    puts $out "[get_property NAME $cell]\t[get_property REF_NAME $cell]\t[get_property LOC $cell]"
  }
}
close $out
close_design
