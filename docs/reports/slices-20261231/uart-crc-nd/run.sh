#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run one independent candidate, always starting from the shared selector.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
kind=${1:?expected uart, fcs or icmp6}
ref=$(realpath "${2:?reference selector run}")
base=$(realpath "${3:?reference region run}")
keys=$(realpath "${4:?private test keys}")
work=$(realpath -m "${5:?new local directory}")
export CARGO_NET_OFFLINE=true PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE GLAUCIDE_COSIM_DIR
case "$kind" in
    uart) ;;
    fcs) unit=eth_tx; suites=(fcs32 eth_tx_native32) ;;
    icmp6) unit=icmpv6; suites=(icmpv6 nd_client) ;;
    *) exit 2 ;;
esac
mkdir "$work"
export TMPDIR="$work"
cd "$root"
(cd "$ref" && sha256sum -c "$here/../selection/input.sha256")
python3 "$here/../check.py" density/region "$base"
mkdir -p "$work/project/tools"
cp -R Cargo.toml Cargo.lock rtl "$work/project/"
cp -R tools/cargo tools/vivado tools/ntpperf "$work/project/tools/"
ln -s "$root"/{third_party,constraints} "$work/project/"
ln -s "$root/tools/golden" "$work/project/tools/"
cp "$ref/shared.rs" "$work/project/rtl/src/selection.rs"
for path in rtl/hdl/arty_debug_uart.v rtl/src/fcs32.rs rtl/src/icmpv6_32.rs; do
    git show "5af99c3:$path" > "$work/project/$path"
done
patch -s --fuzz=0 -p1 -d "$work/project" < "$here/$kind/change.patch"
(cd "$work" && grep '  project/' "$here/$kind/input.sha256" | sha256sum -c -)
if [[ $kind == uart ]]; then
    cp -R "$ref/after" "$work/rtl"
    bash "$here/uart.sh" "$work"
else
    bash "$here/build.sh" "$work" "$keys"
    bash "$here/test.sh" "$work" "${suites[@]}"
    python3 "$here/cosim.py" "$work" "$kind" > "$work/cosim.csv"
    diff -u "$here/$kind/cosim.csv" "$work/cosim.csv"
    FORMAL_GENERATOR="$work/build/release/formal_gen" FORMAL_WORK_DIR="$work/formal" \
        bash tools/formal/prove.sh "$unit" pdr 40
fi
bash "$here/synth.sh" "$work"
if [[ $kind == uart ]]; then
    for name in arty_top.v arty_top_board.v; do
        cmp "$ref/synth/rtl/$name" "$work/synth/rtl/$name"
    done
else
    python3 "$here/equiv.py" "$ref" "$work" "$kind" > "$work/equiv.log"
    grep '^PASS' "$work/equiv.log" | diff -u "$here/$kind/equivalence.txt" -
    python3 "$here/cycles.py" "$work" "$kind"
fi
bash "$here/route.sh" "$work"
python3 "$here/../compare.py" "$base" "$work/region"
