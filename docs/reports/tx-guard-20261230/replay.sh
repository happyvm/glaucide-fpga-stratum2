#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Profiles share packet streams. Their status publication delays differ.
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected compact split RTL}")
full=$(realpath "${2:?expected full split RTL}")
work=$(realpath -m "${3:?expected scratch directory}")
mkdir -p "$work"
export PYTHONDONTWRITEBYTECODE=1 TMPDIR="$work"
for variant in compact full; do
    flags=()
    rtl="$top"
    suffix=
    if [[ $variant == full ]]; then
        flags=(--full)
        rtl="$full"
        suffix=-full
    fi
    python3 "$d/replay_guard.py" "$rtl" "$work/sfd$suffix" | diff -u "$d/results$suffix.csv" -
    python3 "$d/entry.py" "$rtl" "$work/entry$suffix" "${flags[@]}" | diff -u "$d/entry$suffix.csv" -
    echo "$variant SFD and entry PASS"
done
bash "$d/late/run.sh" "$top" | diff -u "$d/late/after.csv" -
python3 "$d/calendar/replay.py" "$top" | diff -u "$d/calendar/after.csv" -
bash "$d/loop.sh" "$top" "$work/loop"
echo "calendar and command PASS"
python3 "$d/recovery/recover.py" "$top" "$work/recovery" --jobs 2 | diff -u "$d/recovery/after.csv" -
python3 "$d/recovery/recover.py" "$top" "$work/release" --release --jobs 2 | diff -u "$d/recovery/release.csv" -
python3 "$d/kod/rate.py" "$top" "$work/kod" --jobs 2 | diff -u "$d/kod/results.csv" -
echo "recovery and RATE PASS"
