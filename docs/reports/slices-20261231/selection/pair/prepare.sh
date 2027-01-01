#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Create isolated Cargo trees. Never change selection.rs in the checkout.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
cd "$root"
work=$(realpath -m "${1:?expected a fresh output directory}")
mkdir "$work"
git show 5af99c3:rtl/src/selection.rs > "$work/original.rs"
patch -s --fuzz=0 -o "$work/base.rs" "$work/original.rs" "$here/base.patch"
for name in base rem square; do
    project="$work/$name/project"
    mkdir -p "$project/tools"
    cp -R Cargo.toml Cargo.lock rtl "$project/"
    cp -R tools/cargo "$project/tools/"
    ln -s "$root/third_party" "$project/third_party"
    ln -s "$root/tools/golden" "$project/tools/golden"
    if [[ $name == base ]]; then
        cp "$work/base.rs" "$project/rtl/src/selection.rs"
        expected=$(awk '$2=="shared.rs" {print $1}' "$here/../input.sha256")
    else
        patch -s --fuzz=0 -o "$work/$name.rs" "$work/base.rs" "$here/$name/change.patch"
        cp "$work/$name.rs" "$project/rtl/src/selection.rs"
        expected=$(awk '$2=="project/rtl/src/selection.rs" {print $1}' "$here/$name/input.sha256")
    fi
    echo "$expected  $project/rtl/src/selection.rs" | sha256sum -c -
done
