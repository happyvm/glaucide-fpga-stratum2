#!/usr/bin/env bash
# Prove the emitted single-entry event queue against a one-word model.
# Usage: tools/formal/arty_event_channel.sh out/top/arty_top.v
set -euo pipefail
rtl=${1:?expected a generated split-clock arty_top.v}
work=$(mktemp -d)
trap 'rm -f "$work"/{channel.v,channel.ys,channel.log}; rmdir "$work"' EXIT
sed -n '/^module arty_top_txhdl_chan_event #(/,/^endmodule$/p' "$rtl" > "$work/channel.v"
widths=$(sed -n 's/^  arty_top_txhdl_chan_event #(\.W(\([0-9]*\))) .*/\1/p' "$rtl" | sort -nu)
test -n "$widths" || { echo "No event channels in $rtl" >&2; exit 1; }
cd "$work"
cat >> channel.v <<'EOF'
module compare #(parameter W = 1)(
  input clk, rst, tx_valid, rx_ready, input [W-1:0] tx_data, output ok
);
  wire tx_ready, rx_valid;
  wire [W-1:0] rx_data;
  arty_top_txhdl_chan_event #(.W(W)) dut(clk,rst,tx_data,tx_valid,tx_ready,rx_data,rx_valid,rx_ready);
  reg occupied = 0;
  reg [W-1:0] payload = 0;
  wire push = tx_valid && !occupied;
  wire pop = rx_ready && occupied;
  always @(posedge clk) begin
    occupied <= !rst && ((occupied && !pop) || push);
    if (push && !rst) payload <= tx_data;
  end
  assign ok = (tx_ready == !occupied) && (rx_valid == occupied)
           && (rx_data == (occupied ? payload : {W{1'b0}}));
endmodule
EOF
for width in $widths; do
    cat > channel.ys <<EOF
read_verilog -noautowire channel.v
chparam -set W $width compare
prep -top compare -flatten
sat -verify -tempinduct -maxsteps 4 -timeout 60 -prove ok 1
EOF
    if ! yosys -s channel.ys > channel.log 2>&1; then
        cat channel.log
        exit 1
    fi
    echo "PASS: W=$width, one-entry queue semantics by induction"
done
