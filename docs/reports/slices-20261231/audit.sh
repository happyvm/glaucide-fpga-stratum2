#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Local post-route reports and image only. Never connect to a board.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
reports=$(dirname "$here")
cd "$(realpath "${1:?expected a fresh work directory containing route/post_route.dcp}")"
dcp="$PWD/route/post_route.dcp"
[[ -s $dcp ]]
for item in sites.tsv paths final gray metrics.csv signoff.txt; do
    if [[ -e $item ]]; then echo "Already exists: $item" >&2; exit 1; fi
done
audit() {
    vivado -mode batch -nojournal -nolog -source "$1" -tclargs "$dcp" "$PWD/$2" > "$2.log" 2>&1 ||
        { tail -25 "$2.log" >&2; return 1; }
}
audit "$here/sites.tcl" sites.tsv
signoff_args=()
case ${2:-standard} in
    r02) audit "$reports/vivado-20261230/paths.tcl" paths; signoff_args=(--r02) ;;
    standard) audit "$reports/vivado-20261230/paths.tcl" paths ;;
    tx-depth) audit "$here/tx-depth/paths.tcl" paths ;;
    *) exit 2 ;;
esac
audit "$reports/retry-20261231/gray.tcl" gray
audit "$reports/local-20261231/signoff.tcl" final
python3 "$reports/t3-path-20261231/measure.py" route paths > metrics.csv
python3 "$reports/local-20261231/signoff.py" final "${signoff_args[@]}" | tee signoff.txt
sha256sum route/post_route.dcp final/arty_sfd.bit > images.sha256
python3 "$here/occupancy.py" sites.tsv route/reports/utilization.rpt > sites.csv
python3 "$here/occupancy.py" --detail sites.tsv route/reports/utilization.rpt > detail.csv
