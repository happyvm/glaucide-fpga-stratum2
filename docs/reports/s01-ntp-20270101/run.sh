#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
prev=$here/../s01-passage-20270101
runner=$(realpath -m "$3").sh
test ! -e "$runner"
test ! -e "$3"
sed -e "s|^here=.*|here='$prev'|" -e "s|cat \"\$here/watch.svh\"|cat '$here/taps.svh' \"\$here/watch.svh\"|" "$prev/run.sh" >"$runner"
grep -q 'taps.svh' "$runner"
bash "$runner" "$@"
