#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "${1:?trial}"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$PWD/project/tools/vivado/bringup_debug.tcl" \
    -tclargs "$PWD/rtl" "$PWD/synth" --sfd-latency >synth.log 2>&1 || { tail -25 synth.log; exit 1; }
