#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
cd "$1"
bash "$here/../s01-turn-20270101/extra.sh" "$PWD"
vivado -mode batch -nojournal -nolog -source "$here/notice.tcl" \
    -tclargs "$PWD/floor39/route/post_route.dcp" "$PWD/notice.csv" >notice.log 2>&1
