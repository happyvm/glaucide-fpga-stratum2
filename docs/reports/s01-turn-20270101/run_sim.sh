#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
ulimit -c 0
here=$(dirname "$(realpath "$0")")
work=$(realpath "$1")
dest=$work
if [[ ${3:-} == locked ]]; then dest=$work/locked; mkdir "$dest"; fi
for version in after before sfd;do
    mode=after
    case $version in
        after) rtl=$work/rtl/arty_top.v ;;
        before) rtl=$(realpath "$2"); mode=before ;;
        sfd) rtl=$work/synth/rtl/arty_top.v ;;
    esac
    bash "$here/build.sh" "$rtl" "$dest/$version" "$mode" "${3:-}" &
done
wait
for version in after before sfd; do
    python3 "$here/replay_cases.py" "$dest/$version" >"$dest/$version.log"
done
