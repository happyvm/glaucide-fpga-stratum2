#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run a single independent implementation from a reviewed synthesis.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
root=$(realpath "$sl/../../..")
input=$(realpath "${1:?original post_synth.dcp}")
work=$(realpath "${2:?parent directory}")
name=${3:?placement experiment}
profile="$name"
manifest="$sl/selection/input.sha256"
case "$name" in
    chan4|chan8|region_merge|region_nopsip|region_both|net_auto|sys_auto|root_auto|all_auto) ;;
    uart_auto) profile=net_auto; manifest="$sl/uart-crc-nd/uart/input.sha256" ;;
    writes|shared) profile=net_auto; manifest="$sl/server/$name/input.sha256" ;;
    *) exit 2 ;;
esac
expected=$(awk '$2=="synth/post_synth.dcp" {print $1}' "$manifest")
echo "$expected  $input" | sha256sum -c -
export PYTHONDONTWRITEBYTECODE=1
cd "$work"
bash "$sl/replay.sh" "$input" "$work/$name" "$profile"
cd "$work/$name"
vivado -mode batch -nojournal -nolog -source "$sl/selection/pair/sync.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/sync.tsv" > sync.log 2>&1
vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/resets" > resets.log 2>&1
