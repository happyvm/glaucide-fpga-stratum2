#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh scratch directory.
set -euo pipefail
gen=$(realpath "${1:?expected top_gen}")
work=$(realpath -m "${2:?expected scratch directory}")
mkdir -p "$work"
here=$(cd "$(dirname "$0")" && pwd)
one="$here/../clock-step-20261230"
two="$here/../double-step-20261230"
four="$here/../four-step-20261230"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export PYTHONDONTWRITEBYTECODE=1
for mode in compact full; do
    flags=()
    if [ "$mode" = full ]; then flags+=(--full); fi
    for scenario in classic xleave contention; do
        variant=()
        if [ "$scenario" != classic ]; then variant+=("--$scenario"); fi
        python3 "$one/step_mii.py" "$gen" "${flags[@]}" "${variant[@]}" > "$work/$mode-$scenario.csv"
    done
    for family in basic xleave; do
        variant=()
        suffix=
        if [ "$family" = xleave ]; then variant+=(--xleave); suffix=-xleave; fi
        python3 "$two/double_mii.py" "$gen" --epoch-width 16 "${flags[@]}" "${variant[@]}" \
            > "$work/$mode-double-two-bit$suffix.csv"
        for scenario in guarded limit reset board-reset; do
            option=()
            if [ "$scenario" != guarded ]; then option+=("--$scenario"); fi
            python3 "$four/four_mii.py" "$gen" "${flags[@]}" "${variant[@]}" "${option[@]}" \
                > "$work/$mode-$scenario$suffix.csv"
        done
    done
done
python3 "$here/compare.py" "$work"
