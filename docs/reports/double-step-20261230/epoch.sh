#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
rtl=$(realpath "${1:?expected generated arty_top.v}")
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/double-step-proof.XXXXXXXX")
echo "Proof directory $work"
cd "$work"
# Work on extracted modules only. Strip generated FORMAL blocks first.
extract() {
    sed -n "/^module arty_top_core_$1(/,/^endmodule$/p" "$rtl" > unit.v
    test "$(grep -c '^module ' unit.v)" = 1
    iverilog -g2012 -E -o "$1.v" unit.v
}
extract epoch_time
cp "$here/epoch_counter.sv" .
sby --prefix "$work/counter" "$here/epoch_counter.sby"

extract rx_path_egress
sed '/^endmodule$/d' rx_path_egress.v > rx.sv
cat "$here/epoch_rx.sv" >> rx.sv
echo endmodule >> rx.sv
sby --prefix "$work/rx" "$here/epoch_rx.sby"

extract sync_engine_state
extract sync_status_send
extract sync_status_receive
cp "$here/epoch_status.sv" .
sby --prefix "$work/status" "$here/epoch_status.sby"

extract server
sed '/^endmodule$/d' server.v > server.sv
cat "$here/epoch_monitor.sv" >> server.sv
echo endmodule >> server.sv
sby --prefix "$work/server" "$here/epoch.sby"
