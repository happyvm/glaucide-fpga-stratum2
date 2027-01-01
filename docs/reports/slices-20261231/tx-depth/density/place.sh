#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
sl=$(realpath "$here/../..")
root=$(realpath "$sl/../../..")
input=$(realpath "${1:?original SFD post_synth.dcp}")
work=$(realpath "${2:?parent directory}")
name=${3:?reference or reduced}
profile=${4:?floor25 or floor39}
case $profile in floor25|floor39) ;; *) exit 2 ;; esac
case $name in
    reference) manifest="$sl/selection/input.sha256"; paths=standard ;;
    reduced) manifest="$sl/tx-depth/input.sha256"; paths=tx-depth ;;
    *) exit 2 ;;
esac
hash=$(awk '$2=="synth/post_synth.dcp" {print $1}' "$manifest")
echo "$hash  $input" | sha256sum --check -
cd "$work"
bash "$sl/replay.sh" "$input" "$work/$name" "$profile" "$paths"
cd "$name"
vivado -mode batch -nojournal -nolog -source "$sl/selection/pair/sync.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/sync.tsv" > sync.log 2>&1
vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/resets" > resets.log 2>&1
