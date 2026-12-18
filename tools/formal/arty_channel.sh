#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the actual emitted split-clock channel to the guarded TxHDL reference.
# Usage: bash tools/formal/arty_channel.sh out/top/arty_top.v
set -euo pipefail
rtl=${1:?expected a generated split-clock arty_top.v}
root=$(cd "$(dirname "$0")/../.." && pwd)
work=$(mktemp -d)
trap 'rm -f "$work"/channel.{v,ys,log}; rmdir "$work"' EXIT

# Expose the hidden slot only in the proof. Its value matters exactly when
# the channel is full. Using this invariant also covers unbounded stalls.
extract() {
    tr -d '\r' < "$1" | sed -n '/^module arty_top_txhdl_chan #(/,/^endmodule$/p' |
        sed -e "s/^module arty_top_txhdl_chan /module $2 /" \
            -e 's/^  input clk,/  output [W-1:0] second, input clk,/' \
            -e '/^endmodule$/i\  assign second = tail;'
}
extract "$root/rtl/hdl/tests/txhdl_channel_ref.v" reference > "$work/channel.v"
extract "$rtl" candidate >> "$work/channel.v"
widths=$(sed -n 's/^  arty_top_txhdl_chan #(\.W(\([0-9]*\))) .*/\1/p' "$rtl" | sort -nu)
test -n "$widths" || { echo "No channel widths in $rtl" >&2; exit 1; }
cd "$work"
cat >> channel.v <<'EOF'
module compare #(parameter W = 1)(
  input clk, rst, tx_valid, rx_ready, input [W-1:0] tx_data, output ok
);
  wire [W-1:0] data_a, data_b, tail_a, tail_b;
  wire ready_a, ready_b, valid_a, valid_b;
  reference #(.W(W)) a(tail_a, clk, rst, tx_data, tx_valid, ready_a, data_a, valid_a, rx_ready);
  candidate #(.W(W)) b(tail_b, clk, rst, tx_data, tx_valid, ready_b, data_b, valid_b, rx_ready);
  assign ok = (ready_a == ready_b) && (valid_a == valid_b)
              && (data_a == data_b)
              && (ready_a || (valid_a && tail_a == tail_b));
endmodule
EOF
for w in $widths; do
    cat > channel.ys <<EOF
read_verilog -noautowire channel.v
chparam -set W $w compare
prep -top compare -flatten
sat -verify -tempinduct -maxsteps 4 -timeout 60 -prove ok 1 -show-inputs -show-outputs
EOF
    if ! yosys -s channel.ys > channel.log 2>&1; then
        echo "Failed at width $w" >&2
        tail -60 channel.log >&2
        exit 1
    fi
    grep -q 'Induction step proven: SUCCESS' channel.log
    echo "PASS: W=$w, channel equivalent by induction"
done
