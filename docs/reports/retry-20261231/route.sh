#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Local batch implementation only. No hardware manager or programmer.
set -euo pipefail
reports=$(dirname "$(dirname "$(realpath "$0")")")
base=$(realpath "${1:?expected work directory with freshly generated profiles}")
cd "$base"
diff -u "$reports/retry-20261231/profiles.csv" profiles.csv
for path in route paths final gray; do
    if [[ -e "$path" ]]; then echo "Use a fresh destination" >&2; exit 2; fi
done
vivado -mode batch -nojournal -nolog -source "$reports/cdc-20261230/route.tcl" \
    -tclargs "$base/profiles/rtl" "$base/route" --sfd-latency
vivado -mode batch -nojournal -nolog -source "$reports/vivado-20261230/paths.tcl" \
    -tclargs "$base/route/post_route.dcp" "$base/paths"
vivado -mode batch -nojournal -nolog -source "$reports/local-20261231/signoff.tcl" \
    -tclargs "$base/route/post_route.dcp" "$base/final"
vivado -mode batch -nojournal -nolog -source "$reports/retry-20261231/gray.tcl" \
    -tclargs "$base/route/post_route.dcp" "$base/gray"
sha256sum route/post_route.dcp final/arty_sfd.bit > images.sha256
