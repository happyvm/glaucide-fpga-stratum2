#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
proof="$root/docs/reports/store-20261231"
src=$(realpath "${1:?expected a trial directory}")
dest="$src/metadata"
mkdir "$dest"
for profile in plain input synth/rtl; do
    d="$dest/${profile##*/}"
    mkdir "$d"
    top="$src/$profile/arty_top.v"
    python3 "$root/tools/formal/arty_metadata.py" "$top" > "$d/codec.log"
    for task in channels producers receive; do
        python3 "$proof/$task.py" "$top" "$d/$task" > "$d/$task.log"
    done
    echo "$profile PASS"
done
