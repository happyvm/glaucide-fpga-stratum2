#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
here=$(dirname "$(realpath "$0")")
base=$(realpath "${1:?expected shared accumulator experiment}")
work=$(realpath -m "${2:?expected new directory}")
mkdir "$work"
cd "$work"
for profile in plain after synth/rtl; do
    tag=${profile##*/}
    top="$base/$profile/arty_top.v"
    for test in jitter filter; do
        python3 "$here/$test.py" "$top" "$tag-$test" > "$tag-$test.log" 2>&1 || {
            tail -15 "$tag-$test.log"
            exit 1
        }
        echo "$profile $test $(tail -1 "$tag-$test.log")"
    done
done
cd rtl-filter
for v in gold trial; do
    yosys -Q -p "read_verilog $v.v; synth_xilinx -family xc7 -top $v -noiopad -noclkbuf -run begin:map_luts; techmap -map +/xilinx/ff_map.v; clean; stat" > "$v.log" 2>&1
    echo "$v"
    grep -E '[[:digit:]] +((CARRY4)|(FDRE)|(RAM32M))$' "$v.log" | tail -3
done
