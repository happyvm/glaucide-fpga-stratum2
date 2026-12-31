#!/usr/bin/env bash
# Formal proof of one unit's check!/assume!/cover! statements.
#   tools/formal/prove.sh <unit> [prove|bmc|cover] [depth]
# <unit> is a name known to rtl/src/bin/formal_gen.rs.
# Needs `pip install yowasp-yosys z3-solver` (or native sby, yosys, z3 on PATH).
# prove = unbounded k-induction; bmc = bounded search; cover = reach cover points.
# FORMAL_SOLVER selects the SMT solver (default: z3).
# FORMAL_STATIC_PEER_IDS=1 models ClientSync's fixed IDs and count for selection.
# FORMAL_ARBITRARY_QUOTA=1 on the plain ntp_server leaves initial quota RAM free.
# UNKNOWN or FAIL exits non-zero: a proof must be a PASS.
set -euo pipefail
cd "$(dirname "$0")/../.."
unit=$1 mode=${2:-prove} depth=${3:-30}
# Native tools win; otherwise shim the YoWASP ones under the names sby expects.
shim=$PWD/out/formal/bin; mkdir -p "$shim"
for pair in sby:yowasp-sby yosys:yowasp-yosys yosys-smtbmc:yowasp-yosys-smtbmc yosys-witness:yowasp-yosys-witness; do
  n=${pair%%:*}; w=${pair##*:}
  command -v "$n" >/dev/null 2>&1 || { command -v "$w" >/dev/null && ln -sf "$(command -v "$w")" "$shim/$n"; }
done
export PATH="$shim:$PATH"
SBY=sby
work=${FORMAL_WORK_DIR:-out/formal}/$unit
mkdir -p "$work"
if [ -n "${FORMAL_GENERATOR:-}" ]; then
  "$FORMAL_GENERATOR" "$unit" > "$work/$unit.v"
else
  cargo run -q -p ntp_fpga --bin formal_gen -- "$unit" > "$work/$unit.v"
fi
multiclock=
monitor=
profile=
if [ "$unit" = tx_path ]; then
  # The hardware reset wrapper guarantees a reset edge in both domains.
  # Insert this test-environment assumption only in the proof artifact.
  monitor=tools/formal/tx_path_reset.vh
  multiclock="multiclock on"
elif [[ $unit == ntp_server && ${FORMAL_ARBITRARY_QUOTA:-0} == 1 ]]; then
  monitor=tools/formal/ntp_server_invariants.vh
elif [[ $unit == ipv4_tx || $unit == ipv6_tx ]]; then
  monitor=tools/formal/ip_tx_invariants.vh
  if [[ $unit == ipv6_tx ]]; then profile="-DFORMAL_IPV6_TX"; fi
elif [ "$unit" = clock_filter ]; then
  # Prove the reach and timestamp invariants alongside every RTL assertion.
  monitor=tools/formal/clock_filter_invariants.vh
elif [ "$unit" = servo ]; then
  monitor=tools/formal/servo_invariants.vh
elif [ "$unit" = selection ]; then
  monitor=tools/formal/selection_invariants.vh
  if [[ ${FORMAL_STATIC_PEER_IDS:-0} == 1 ]]; then
    profile="-DFORMAL_STATIC_PEER_IDS"
    echo "selection: assuming compile-time peer_ids and n_en as in ClientSync"
  fi
fi
if [ -n "$monitor" ]; then
  python3 - "$work/$unit.v" "$monitor" <<'PYEOF'
from pathlib import Path
import sys
path = Path(sys.argv[1])
source = path.read_text()
if source.count("endmodule") != 1:
    raise ValueError("formal top must be a single module")
if Path(sys.argv[2]).name == "ntp_server_invariants.vh":
    # Prove safety for all initial counter values, including the actual
    # zero image. Preserve subsequent reads, writes and all assertions.
    init = "  initial for (rl_i = 0; rl_i < 4096; rl_i = rl_i + 1) rl[rl_i] = 0;"
    if source.count(init) != 1:
        raise ValueError("expected one quota RAM initialization")
    source = source.replace(init, "")
path.write_text(source.replace("endmodule", Path(sys.argv[2]).read_text() + "\nendmodule"))
PYEOF
fi
case "$unit" in
  csum|csum32|udp4_rx|udp6_rx|udp_rx32)
    if [[ $unit == csum || $unit == csum32 ]]; then profile="-DFORMAL_STANDALONE_CSUM"; fi
    # The UDP selectors instantiate the same Csum32 under different names.
    python3 - "$work/$unit.v" tools/formal/csum_invariants.vh "$unit" <<'PYEOF'
from pathlib import Path
import sys
path, monitor = map(Path, sys.argv[1:3])
source = path.read_text()
marker = '// checksum packet-active bit matches the byte-count witness'
if source.count(marker) != 1:
    raise ValueError('expected exactly one checksum engine')
end = source.index('endmodule', source.index(marker))
source = source[:end] + monitor.read_text() + source[end:]
if sys.argv[3].startswith('udp'):
    marker = '// UDP32 payload has a positive remaining length'
    if source.count(marker) != 1:
        raise ValueError('expected exactly one UDP receive engine')
    end = source.index('endmodule', source.index(marker))
    source = source[:end] + monitor.with_name('udp_rx_invariants.vh').read_text() + source[end:]
path.write_text(source)
PYEOF
    ;;
esac
# PDR (mode `pdr`) needs a native yosys-abc: YOSYS_ABC=/path/to/yosys-abc (e.g. from
# `pip install pyosys` in a venv: <venv>/lib/pythonX/site-packages/pyosys/yosys-abc).
if [ -n "${YOSYS_ABC:-}" ]; then ln -sf "$YOSYS_ABC" "$shim/yosys-abc"; fi
solver=${FORMAL_SOLVER:-z3}
case $mode in
  pdr)   engine="abc pdr"; smtmode=prove; aig="aigsmt none" ;;
  prove) engine="smtbmc $solver"; smtmode=prove ;;
  bmc)   engine="smtbmc $solver"; smtmode=bmc ;;
  cover) engine="smtbmc $solver"; smtmode=cover ;;
  *) echo "Unknown formal mode: $mode" >&2; exit 2 ;;
esac
# Some Yosys releases have no read_verilog -unroll-limit option.
unroll=
if yosys -Q -T -p 'help read_verilog' | grep -F -- '-unroll-limit' >/dev/null; then
  unroll="-unroll-limit 100000"
fi
cat > "$work/$unit.sby" <<SBYEOF
[options]
mode $smtmode
depth $depth
${aig:-}
${multiclock}
[engines]
$engine
[script]
read_verilog -formal -DFORMAL $profile $unroll $unit.v
prep -top $unit
[files]
$unit.v
SBYEOF
( cd "$work" && "$SBY" -f "$unit.sby" )
