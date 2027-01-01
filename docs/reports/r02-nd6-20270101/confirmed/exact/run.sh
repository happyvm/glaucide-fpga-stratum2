#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
profiles=$(realpath "$1")
work=$(realpath "$2")
test -d "$work"
unset PYTHONOPTIMIZE
bash "$here/build.sh" "$profiles/rtl/arty_top.v" "$work/compact"
bash "$here/build.sh" "$profiles/synth/rtl/arty_top.v" "$work/sfd"
jobs=()
for profile in compact sfd; do
    dest="$work/$profile"
    for pair in normal:16 equal:17108938 short:17108940 paused:67109376; do
        name=${pair%:*}
        "$dest/obj/Vexact" "${pair#*:}" >"$dest/$name.log" 2>"$dest/$name.time" &
        jobs+=("$!")
    done
done
failed=0
for job in "${jobs[@]}"; do
    wait "$job" || failed=1
done
(( failed == 0 ))
python3 -B "$here/check.py" "$work"
