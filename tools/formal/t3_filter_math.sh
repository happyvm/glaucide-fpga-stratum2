#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Prove the arithmetic in the actual split-clock generated Verilog.
set -euo pipefail
rtl=$(realpath "${1:?expected split-clock arty_top.v}")
work=$(mktemp -d)
trap 'rm -f "$work"/{server,filter}.{v,ys,log}; rmdir "$work"' EXIT
cd "$work"
sed -n '/^module arty_top_core_server(/,/^endmodule$/p' "$rtl" | sed '/^endmodule$/d' >server.v
cat >>server.v <<'EOF'
    // Board profile has xleave enabled. Compare against the original
    // modular subtraction, clamp and distinct timestamp calculation.
    wire [63:0] predicted = t3p == 0 ? 64'd1 : t3p;
    wire [63:0] difference = predicted - m_rxts;
    wire [63:0] basic_ref = difference[63] ? m_rxts : predicted;
    wire [63:0] increment = m_rxts + 1;
    wire [63:0] distinct_ref = basic_ref == m_rxts ?
        (increment == 0 ? 64'd1 : increment) : basic_ref;
    (* keep *) wire ok = distinct_t3 == distinct_ref;
endmodule
EOF
# Newer frontends cap loop unrolling. Older versions accept the same
# initialization loop by default and do not recognize this option.
limit=
if yosys -Q -T -p 'help read_verilog' | grep -q -- '-unroll-limit'; then
    limit='-unroll-limit 10000'
fi
cat >server.ys <<EOF
read_verilog -noautowire $limit server.v
hierarchy -top arty_top_core_server
proc
cutpoint w:t3p w:m_rxts
setattr -unset init w:*
delete -output o:*
opt_clean -purge
opt -full
sat -verify -prove ok 1
EOF
sed -n '/^module arty_top_core_sync_engine_filter(/,/^endmodule$/p' "$rtl" | sed '/^endmodule$/d' >filter.v
cat >>filter.v <<'EOF'
    wire [63:0] term = r < 8 ? {27'b0,rank_disp} >> ({1'b0,r} + 1) : 0;
    wire [63:0] previous = {28'b0,dsum};
    wire [63:0] reference = previous + term;
    localparam [63:0] MAX_DISP = 64'd1 << 36;
    wire [63:0] bound = MAX_DISP - (MAX_DISP >> r);
    wire bounded = rank_disp <= MAX_DISP && r < 8 && previous <= bound;
    (* keep *) wire ok = !bounded || (reference < MAX_DISP && dsum_n == reference);
endmodule
EOF
cat >filter.ys <<'EOF'
read_verilog -noautowire filter.v
hierarchy -top arty_top_core_sync_engine_filter
proc
cutpoint w:r w:dsum w:rank_disp
setattr -unset init w:*
delete -output o:*
opt_clean -purge
opt -full
sat -verify -prove ok 1
EOF
for unit in server filter; do
    if ! yosys -s "$unit.ys" >"$unit.log" 2>&1; then
        tail -40 "$unit.log"
        exit 1
    fi
    grep -q 'SAT proof finished - no model found: SUCCESS' "$unit.log"
    echo "PASS: $unit arithmetic equivalence"
done
