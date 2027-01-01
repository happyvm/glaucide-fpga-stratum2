#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
mkdir "$3"
compact=$(realpath "$1")
sfd=$(realpath "$2")
cd "$3"
python3 - "$here" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).parents[1]/"s01-access-20270101"))
from cases import gen
data=gen.stream(['ntp4',320,'ntp6',320,'signed4',320,'signed6'])
assert data.count(chr(10))==3532
Path("mii.hex").write_text(data)
PY
simulate() {
    bash "$here/build.sh" "$1" "$PWD/$2"
    "$PWD/$2/obj/Vcalendar_tb" +li=1 +ticks=3000000 +pn=5 +ps=15 +words=3532 >"$2.log"
}
simulate "$compact" compact &
first=$!
simulate "$sfd" sfd
wait "$first"
python3 "$here/measure.py" "$PWD" >leap.csv
cmp leap.csv "$here/leap.csv"
