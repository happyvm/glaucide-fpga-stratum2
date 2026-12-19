#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the two discipline engines with identical submodules and inputs.
set -euo pipefail
rtl=${1:?expected default split-clock arty_top.v}
root=$(cd "$(dirname "$0")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -f "$work"/{ref.v,sim}; rmdir "$work"' EXIT
sed -n '/^module arty_top_core_sync_engine(/,/^endmodule$/p' "$rtl" |
    sed 's/^module arty_top_core_sync_engine(/module reference_engine(/;
         s/arty_top_txhdl_chan_selected #/arty_top_txhdl_chan #/;
         s/arty_top_txhdl_chan_event #/arty_top_txhdl_chan #/' > "$work/ref.v"
test "$(grep -c '^  arty_top_txhdl_chan_selected #' "$rtl")" -eq 3
iverilog -g2012 -DCHECK_SELECTION -s selected_flow_tb -o "$work/sim" \
    "$rtl" "$work/ref.v" "$root/rtl/hdl/tests/selected_flow_tb.sv"
vvp "$work/sim"
