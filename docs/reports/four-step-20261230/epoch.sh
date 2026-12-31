#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
rtl=$(realpath "${1:?expected generated arty_top.v}")
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/four-step-proof.XXXXXXXX")
echo "Proof directory $work"
cd "$work"
# Work on extracted modules only. Strip generated FORMAL blocks first.
extract() {
    sed -n "/^module arty_top_core_$1(/,/^endmodule$/p" "$rtl" > unit.v
    test "$(grep -c '^module ' unit.v)" = 1
    iverilog -g2012 -E -o "$1.v" unit.v
}
extract epoch_time
sed '/^endmodule$/d' epoch_time.v > counter.sv
cat "$here/epoch_counter.sv" >> counter.sv
echo endmodule >> counter.sv
sby --prefix "$work/counter" "$here/epoch_counter.sby"

extract rx_path_egress
sed '/^endmodule$/d' rx_path_egress.v > rx.sv
cat "$here/epoch_rx.sv" >> rx.sv
echo endmodule >> rx.sv
sby --prefix "$work/rx" "$here/epoch_rx.sby"

extract sync_engine_state
extract sync_status_send
extract sync_status_receive
extract server
# Guarded tops reserve bit 5 of the internal stratum byte. Refuse mixed
# revisions instead of silently running the older scoreboard on a new DUT.
guarded=0
for module in sync_engine_state sync_status_receive server; do
    case "$module" in
        sync_engine_state) marker='assign inhibit =' ;;
        sync_status_receive) marker='assign guard =' ;;
        server) marker='assign tx_guard =' ;;
    esac
    if grep -Fq "$marker" "$module.v"; then
        guarded=$((guarded + 1))
    fi
done
if [[ $guarded != 0 && $guarded != 3 ]]; then
    echo "Inconsistent TX guard across the three extracted modules" >&2
    exit 1
fi
# The subsequent client campaign widened Selected. Keep both revisions replayable.
if grep -Fq 'input [508:0] sel_data' sync_engine_state.v; then
    echo '`define FULL_SELECTION_EPOCH' > epoch_status.sv
elif grep -Fq 'input [493:0] sel_data' sync_engine_state.v; then
    : > epoch_status.sv
else
    echo "Unexpected Selected layout" >&2
    exit 1
fi
cat "$here/epoch_status.sv" >> epoch_status.sv
sed '/^endmodule$/d' server.v > server.sv
if [[ $guarded == 3 ]]; then
    echo "Checking the month-end TX guard"
    sed -i '1i`define EPOCH_TX_GUARD' epoch_status.sv server.sv
    # Check the schedule and hold independently of the emitted counter.
    # The calendar itself takes 18 discipline edges to initialize.
    sed -i '/^endmodule$/d' sync_engine_state.v
    cat >> sync_engine_state.v <<'SV'
  reg [4:0] expected_guard = 0;
  wire [31:0] remaining = calendar_boundary - time_rw[95:64];
  wire month_close = calendar_window && (remaining == 1 || remaining == 2)
                     && time_rw[63:58] == 6'h3f;
  always @(posedge clk_sync) begin
    if (rst_sync) expected_guard <= 0;
    else begin
      assert (stratum[5] == (expected_guard != 0));
      if (month_close) expected_guard <= 31;
      else if (expected_guard != 0) expected_guard <= expected_guard - 1;
    end
  end
endmodule
SV
    sed 's/^cover: depth 13$/cover: depth 24/' "$here/epoch_status.sby" > status.sby
else
    cp "$here/epoch_status.sby" status.sby
fi
sby --prefix "$work/status" status.sby

cat "$here/epoch_monitor.sv" >> server.sv
echo endmodule >> server.sv
sby --prefix "$work/server" "$here/epoch.sby"
