#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Rebuild and compare both routed profiles locally. No JTAG or network test.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
d=$(dirname "$here")
root=$(realpath "$here/../../../..")
cd "$root"
regression=$(realpath "${REGRESSION_KEYS:?set the private R02 fixture}")
physical=$(realpath "${BOARD_KEYS:?set the private lab fixture}")
test -r "$regression" && test -r "$physical"
mkdir -p out
work=$(mktemp -d "$root/out/r02-routes.XXXXXXXX")
echo "Private work directory: $work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target" CARGO_NET_OFFLINE=true
export SOURCE_DATE_EPOCH=1798761600 PYTHONDONTWRITEBYTECODE=1
for profile in regression physical; do
    w="$work/$profile"
    mkdir "$w"
    bash "$d/implement.sh" "$w" "${!profile}"
    (cd "$w/floor39" && sha256sum -c images.sha256)
    bash "$d/observe.sh" "$w"
    (cd "$w" && vivado -mode batch -nojournal -nolog \
        -source "$d/../r02-nd6-20270101/floor39/sfd.tcl" \
        -tclargs "$w/floor39/route/post_route.dcp" "$w/nd-sfd" nd6 >nd-sfd.log 2>&1)
    python3 "$d/timing.py" "$w" --arty | diff -u "$here/floor39/timing.txt" -
    for group in paths blocks clocks; do
        python3 "$d/discipline/integration/floor39/compare.py" \
            "$group" arty "$w/floor39/route/reports" | diff -u "$here/floor39/$group.csv" -
    done
done
python3 "$here/identity.py" "$work/regression" "$work/physical" | diff -u "$here/inputs.sha256" -
