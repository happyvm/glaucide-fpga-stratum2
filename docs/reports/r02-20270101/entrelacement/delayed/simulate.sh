#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with COMPACT, SFD and a new private directory.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$PWD
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath "$3")
export PYTHONPATH="$root:$root/tools:$root/tools/golden:${PYTHONPATH:-}" PYTHONDONTWRITEBYTECODE=1
build_delayed() {
    mkdir "$work/$1"
    verilator --binary --timing -j 6 -Wno-fatal --top-module calendar_tb --Mdir "$work/$1/obj" \
        "$work/top.sv" "$2" "$root"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$work/$1/build.log" 2>&1
}
run_delayed() (
    dir="$work/$1/$2-$3"
    mkdir "$dir"
    cd "$dir"
    count=$(python3 "$here/cases_mii.py" "$2" "$3")
    args=()
    if [[ $3 == control ]]; then args=(+quick); fi
    "$work/$1/obj/Vcalendar_tb" +li=1 +ticks=3000000 +pn=5 +ps=15 +words="$count" "${args[@]}" >trace.log 2>&1
)
if [[ ${4:-build} == build ]]; then
    mkdir "$work"
    python3 "$here/generate.py" "$work/top.sv"
    build_delayed compact "$compact"
    build_delayed sfd "$sfd"
fi
pids=()
for profile in compact sfd;do
    for mode in plain4 plain6 signed4 signed6;do
        run_delayed "$profile" "$mode" control
        run_delayed "$profile" "$mode" hold &
        pids+=("$!")
    done
done
failed=0
for job in "${pids[@]}";do wait "$job" || failed=1;done
exit "$failed"
