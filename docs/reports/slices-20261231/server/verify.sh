#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Accept separate generated profiles (verify/) and the diagnostic top (synth/rtl/).
set -euo pipefail
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
base=$(realpath "${1:?expected reference run with verify and synth directories}")
run=$(realpath "${2:?expected candidate run}")
kind=${3:?expected writes or shared}
keys=$(realpath "${4:?expected local synthetic benchmark file}")
out=$(realpath -m "${5:?expected fresh work directory}")
[[ $kind == writes || $kind == shared ]]
mkdir "$out"
export PYTHONDONTWRITEBYTECODE=1
for unit in gold trial; do
    src="$base"
    if [[ $unit == trial ]]; then src="$run"; fi
    python3 "$here/extract.py" "$src/verify" "$base/verify" "$out/$unit"
    python3 "$here/extract.py" --sfd "$src/synth/rtl" "$base/synth/rtl" "$out/$unit"
done
for profile in server plain rtl sfd; do
    python3 "$here/equivalence.py" "$out/gold/$profile" "$out/trial/$profile" "$out/proof-$profile" "$kind"
done
python3 "$here/channel.py" "$out/channel" "$run"/{verify/{server,native,plain,full,rtl},synth/rtl}/arty_top.v
python3 "$here/replay.py" "$out/gold/sfd" "$out/trial/sfd" "$keys" "$out/sim" "$kind"
python3 "$here/negative.py" "$out/gold/sfd" "$out/trial/sfd" "$out/negative" "$kind"
export FORMAL_ARBITRARY_QUOTA=1 FORMAL_WORK_DIR="$out/formal" FORMAL_GENERATOR="$run/build/release/formal_gen"
(cd "$run/project" && bash tools/formal/prove.sh ntp_server prove 3) > "$out/prove.log" 2>&1
grep 'DONE (PASS, rc=0)' "$out/prove.log"
"$FORMAL_GENERATOR" ntp_server > "$out/zero.v"
iverilog -g2012 -s plain -o "$out/zero" "$out/zero.v" "$root/docs/reports/offline-20261231/plain.sv"
vvp "$out/zero" | tee "$out/zero.log"
grep -q '^PASS normal, RATE and silent from zero$' "$out/zero.log"
