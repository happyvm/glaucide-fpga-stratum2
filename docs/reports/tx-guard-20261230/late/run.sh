#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
d=$(dirname "$(realpath "$0")")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
iverilog -g2012 -s late -o "$work/sim" "$1" "$d/late.sv"
shift
vvp -n "$work/sim" "$@" | sed '/^.*: \$finish called at /d'
