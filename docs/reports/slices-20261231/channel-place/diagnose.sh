#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Extract physical diagnostics for these two rejected placements only.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
base=$(realpath "${1:?original net_auto directory}")
work=$(realpath "${2:?parent of chan4 and chan8}")
cd "$work"
mkdir net_auto
for name in net_auto chan4 chan8; do
    run="$work/$name"
    if [[ $name == net_auto ]]; then run=$base; fi
    dcp="$run/route/post_route.dcp"
    export_table() {
        vivado -mode batch -nojournal -nolog -source "$1" -tclargs "$dcp" "$work/$name/$2" \
            > "$work/$name/$2.log" 2>&1
    }
    export_table "$here/registers.tcl" registers.tsv
    if [[ $name == net_auto ]]; then continue; fi
    [[ ! -e $run/signoff.txt && ! -e $run/final/arty_sfd.bit ]]
    if [[ $name == chan4 ]]; then
        grep -Fxq 'timing failure max' "$run/route.log"
        export_table "$here/failed.tcl" failure.tsv
    else
        grep -Fq 'RTSTAT-2#1 Error' "$run/route/reports/bitstream_checks.rpt"
    fi
    if [[ ! -s $run/sites.tsv ]]; then export_table "$sl/sites.tcl" sites.tsv; fi
    export_table "$sl/controls.tcl" controls.rpt
    (cd "$run"
     sha256sum route/post_route.dcp > routed.sha256
     python3 "$sl/occupancy.py" sites.tsv route/reports/utilization.rpt > sites.csv
     python3 "$sl/occupancy.py" --detail sites.tsv route/reports/utilization.rpt > detail.csv)
done
