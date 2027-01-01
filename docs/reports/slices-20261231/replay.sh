#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Start from an existing SFD post-synthesis checkpoint, never a post-place DCP.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
input=$(realpath "${1:?expected post_synth.dcp}")
dest=${2:?expected fresh work directory}
placement=AltSpreadLogic_high
reset_args=()
case "${3:?expected a placement profile}" in
    high) opt=Default ;;
    area) opt=ExploreArea ;;
    floor25|floor39|chan4|chan8|net256|net512|sys128|merge|region|force128|force512|region_merge|region_nopsip|region_both|net_auto|sys_auto|root_auto|all_auto) opt=ExploreArea; reset_args=("$3") ;;
    medium) opt=ExploreArea; placement=AltSpreadLogic_medium ;;
    seq) opt=ExploreSequentialArea ;;
    compact) opt=ExploreArea; placement=Default ;;
    *) echo "Use high, area, medium, seq, compact, floor25, floor39, chan4, chan8, net256, net512, sys128, merge, region, force128, force512, region_merge, region_nopsip, region_both, net_auto, sys_auto, root_auto or all_auto" >&2; exit 2 ;;
esac
[[ -s $input && ! -e $dest ]]
mkdir "$dest"
cd "$dest"
sha256sum "$input" > input.sha256
vivado -mode batch -nojournal -nolog -source "$here/route.tcl" \
    -tclargs "$input" "$PWD/route" "$opt" "$placement" "${reset_args[@]}" > route.log 2>&1 ||
    { tail -25 route.log >&2; exit 1; }
# A positive slack can coexist with a partially routed net. Stop before bitgen.
grep -Eq '# of nets with routing errors\.+ +: +0 :' route/reports/route_status.rpt ||
    { echo "Missing or incomplete route. See route/reports/route_status.rpt" >&2; exit 1; }
bash "$here/audit.sh" "$PWD" "${4:-standard}"
vivado -mode batch -nojournal -nolog -source "$here/controls.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/controls.rpt" > controls.log 2>&1 ||
    { tail -25 controls.log >&2; exit 1; }
