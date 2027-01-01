# SPDX-License-Identifier: Apache-2.0
# Verify that the application diagnostics persist after implementation.
open_checkpoint [lindex $argv 0]
set out [open [lindex $argv 1] w]
puts $out "family,register,flops"
foreach family {4 6} {
    foreach field {notice error_count last_kind last_ports last_info last_local last_remote} {
        set pattern "*/errors${family}/${field}_reg*"
        set cells [get_cells -quiet -hierarchical -filter "NAME =~ $pattern && REF_NAME =~ FD*"]
        puts $out "$family,$field,[llength $cells]"
    }
}
close $out
close_design
