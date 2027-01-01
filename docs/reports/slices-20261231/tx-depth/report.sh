#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
net=$(realpath "${1:?reference net_auto run}")
cd "$(realpath "${2:?trial directory}")"
trial="$PWD/net_auto"
[[ $(awk '{print $1}' "$trial/input.sha256") == "$(sha256sum synth/post_synth.dcp | cut -d' ' -f1)" ]]
for run in "$net" "$trial"; do
    log="$run/route.log"
    grep -Fxq 'Reset experiment net 128 ->  on u_reset/rst_net mode=' "$log"
    grep -Fxq 'Reset experiment sys 64 -> 64 on u_reset/rst mode=CLOCK_REGION' "$log"
    grep -Fxq '# set_clock_uncertainty -hold 0.050 $clocks' "$log"
    grep -Fxq 'PASS' "$run/signoff.txt"
    (cd "$run" && sha256sum -c images.sha256)
done
grep -Fxq 'Reset experiment root on u_reset/startup_hold mode=CLOCK_REGION' "$trial/route.log"
diff -u <(grep -E '^Command: (opt|place|phys_opt|route)_design( |$)' "$net/route.log") \
        <(grep -E '^Command: (opt|place|phys_opt|route)_design( |$)' "$trial/route.log")
python3 "$sl/compare.py" "$net" "$trial" | sed 's/^net_auto,/tx-depth,/' >comparison.csv
python3 "$here/packing.py" "$net" "$trial" >packing.csv
python3 "$sl/density/measure_density.py" "$net" "$trial" | sed '3s/^net_auto,/tx-depth,/' >controls.csv
python3 "$sl/auto/resets.py" "$net" "$trial" | sed '6,$s/^net_auto,/tx-depth,/' >resets.csv
python3 "$sl/auto/paths.py" "$net" "$trial" | sed '3s/^net_auto,/tx-depth,/' >paths.csv
python3 "$sl/packing/fill.py" "$net" "$trial" | sed '3s/^net_auto,/tx-depth,/' >fill.csv
cat comparison.csv packing.csv controls.csv
