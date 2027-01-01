#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run the local NUD regression on newly generated tops, inside a private workspace.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
tops=$(realpath "$1")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/r02-nud.XXXXXXXX")
printf 'R02 %s\n' "$work" >&2
export TMPDIR="$work" CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$work/target}"
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
dad="$here/../dad"
(cd "$tops" && sha256sum -c "$here/inputs.sha256")
c="$tops/rtl/arty_top.v"
s="$tops/synth/rtl/arty_top.v"
p="$tops/plain/arty_top.v"
python3 "$here/formal/prove.py" "$c" "$s" "$p" "$work/proof" | diff -u "$here/formal/results.txt" -
python3 "$here/control/prove.py" "$c" "$s" "$work/control" | diff -u "$here/control/results.txt" -
mkdir "$work/mii"
python3 "$here/mii/run.py" "$tops" "$work/mii" | diff -u "$here/mii/results.csv" -
python3 "$here/mii/run.py" --recheck "$tops" "$work/mii" | diff -u "$here/mii/results.csv" -
python3 "$dad/formal/prove.py" "$work/dad" "$c" "$s" "$p" | diff -u "$here/control/dad.txt" -
python3 "$dad/mii/run.py" "$work/startup" "$c" "$s" > "$work/dad.csv"
# Exact comparison after checking these profiles against the new manifest.
cut -d, --complement -f2 "$work/dad.csv" | diff -u <(cut -d, --complement -f2 "$dad/mii/results.csv") -
cargo test --release --offline --locked -p ntp_fpga -j 8 --no-run --message-format=json \
    --test control32 --test nd_client --test ntp_client --test top_split32 > "$work/benches.jsonl"
python3 "$here/cosim.py" "$work" | tee "$work/cosim.csv" | diff -u "$here/cosim.csv" -
