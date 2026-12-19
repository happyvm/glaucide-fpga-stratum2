#!/usr/bin/env bash
# Verify the actual generated TX-completion bridge of the split-clock Arty.
# Usage: tools/formal/event_cross.sh <arty_top.v> [work-directory]
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
rtl=$(realpath "$1")
work=$(realpath -m "${2:-$root/out/formal/event_cross}")
mkdir -p "$work"
python3 - "$rtl" "$work/event.v" <<'PY'
from pathlib import Path
import re
import sys

rtl = Path(sys.argv[1]).read_text()
module = re.findall(r"^module arty_top_core_stamp_tx_cross\(.*?^endmodule", rtl, re.M | re.S)
assert len(module) == 1, "expected one generated completion bridge"
Path(sys.argv[2]).write_text(module[0] + "\n")
PY
cp "$root/tools/formal/event_cross_harness.v" "$work/harness.v"
cd "$work"
cat > prove.sby <<'SBY'
[options]
mode prove
depth 32
multiclock on
aigsmt none
[engines]
abc pdr
[script]
read_verilog -formal -DFORMAL event.v harness.v
prep -top event_formal
[files]
event.v
harness.v
SBY
sed -e 's/mode prove/mode cover/' -e '/aigsmt none/d' \
    -e "s/abc pdr/smtbmc ${FORMAL_SOLVER:-z3}/" -e 's/depth 32/depth 96/' \
    prove.sby > cover.sby
sby -f prove.sby
sby -f cover.sby
