#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
top=$(realpath "$1")
dest=$(realpath -m "$2")
mkdir -p "$dest"
export TMPDIR="$dest"
python3 - "$top" "$dest/test.v" <<'PY'
from pathlib import Path
import re
import sys
text = Path(sys.argv[1]).read_text()
for i in range(4):
    text,n = re.subn(rf"assign up{i}_addr = 128'b[01]{{128}};",
                     f"assign up{i}_addr = 128'h20010db800990000000000000000000{i+1};",text)
    assert n == 1
    text,n = re.subn(rf"assign up{i}_v6 = 0;", f"assign up{i}_v6 = 1;",text)
    assert n == 1
Path(sys.argv[2]).write_text(text)
PY
sha256sum "$top" "$dest/test.v" | cut -d' ' -f1 >"$dest/digests"
verilator --cc --exe --build -O3 -j 10 -CFLAGS '-O3 -march=native' \
   -MAKEFLAGS 'OPT_FAST="-O3 -march=native"' -Wno-fatal --top-module exact \
   --Mdir "$dest/obj" "$here/top.sv" "$dest/test.v" "$here/exact.cpp" \
   "$root"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$dest/build.log" 2>&1
