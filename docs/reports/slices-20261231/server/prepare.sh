#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Rebuild the three independent source trees from the common baseline.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
cd "$root"
work=$(realpath -m "${1:?expected a fresh work directory}")
mkdir "$work"
git show 5af99c3:rtl/src/selection.rs > "$work/selection.old"
patch -s --fuzz=0 -o "$work/selection.rs" "$work/selection.old" "$here/../selection/pair/base.patch"
git show 5af99c3:rtl/src/ntp_server32.rs > "$work/base.rs"
git show 5af99c3:tools/formal/ntp_server_invariants.vh > "$work/base.vh"
(cd "$work"; sha256sum -c "$here/base.sha256")
for name in gold writes shared; do
    project="$work/$name/project"
    mkdir -p "$project/tools/formal"
    cp -R Cargo.toml Cargo.lock rtl "$project/"
    cp -R tools/cargo "$project/tools/"
    cp tools/formal/prove.sh "$project/tools/formal/"
    ln -s "$root/third_party" "$project/third_party"
    ln -s "$root/tools/golden" "$project/tools/golden"
    cp "$work/selection.rs" "$project/rtl/src/"
    if [[ $name == gold ]]; then
        cp "$work/base.rs" "$project/rtl/src/ntp_server32.rs"
    else
        patch -s --fuzz=0 -o "$work/$name.rs" "$work/base.rs" "$here/$name/change.patch"
        cp "$work/$name.rs" "$project/rtl/src/ntp_server32.rs"
        (cd "$work/$name"; head -n1 "$here/$name/input.sha256" | sha256sum -c -)
    fi
    if [[ $name == shared ]]; then
        patch -s --fuzz=0 -o "$project/tools/formal/ntp_server_invariants.vh" \
            "$work/base.vh" "$here/shared/monitor.patch"
    else
        cp "$work/base.vh" "$project/tools/formal/ntp_server_invariants.vh"
    fi
done
