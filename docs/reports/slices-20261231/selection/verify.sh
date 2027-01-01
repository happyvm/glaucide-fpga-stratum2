#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the generated client profiles and replay the selector against the corpus.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
generator=$(realpath "${1:?expected candidate top_gen}")
ref=$(realpath "${2:?expected lot 26 build directory}")
out=$(realpath -m "${3:?expected fresh work directory}")
kind=${4:-cluster}
case "$kind" in
    cluster) before="$ref/profiles" ;;
    rem|square) before=$(realpath "${5:?expected profiles from the 13012-slice selector}") ;;
    *) echo "Use cluster, rem or square" >&2; exit 2 ;;
esac
mkdir "$out"
export PYTHONDONTWRITEBYTECODE=1
(cd "$ref" && sha256sum -c "$here/../input.sha256")
native=(--with-client --native32)
split=("${native[@]}" --split-clocks --fr-upstream)
signed=("${split[@]}" --cmac-server-keys="$ref/profiles/synthetic.keys")
"$generator" "$out/server"
"$generator" "$out/native" "${native[@]}"
"$generator" "$out/plain" "${split[@]}"
"$generator" "$out/rtl" "${signed[@]}"
"$generator" "$out/full" "${signed[@]}" --full-metadata
diff -qr "$before/server" "$out/server"
for profile in native plain rtl full; do
    for f in arty_reset.v arty_top_board.v files.f; do
        cmp "$before/$profile/$f" "$out/$profile/$f"
    done
    python3 "$here/equivalence.py" "$before/$profile/arty_top.v" \
        "$out/$profile/arty_top.v" "$out/proof-$profile" "$kind" > "$out/$profile.log" 2>&1 ||
        { tail -20 "$out/$profile.log" >&2; exit 1; }
    echo "$profile $(tail -1 "$out/$profile.log")"
done
python3 "$here/replay.py" "$before/rtl/arty_top.v" "$out/rtl/arty_top.v" "$out/cycles" "$kind"
