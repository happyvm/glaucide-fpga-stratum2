#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Generated compact and diagnostic RTL, new output directory.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
cd "$root"
work=$(realpath -m "$3")
python3 "$here/bind.py" "$1" "$2" "$work"
python3 "$here/../step/prove.py" "$work"
for top in "$1" "$2"; do
    bash tools/formal/selected_stages.sh "$top"
    iverilog -g2012 -s selection_tb -o "$work/selection_tb" rtl/hdl/tests/selection_tb.sv "$top"
    vvp "$work/selection_tb"
    iverilog -g2012 -s clock_filter_tb -o "$work/filter_tb" rtl/hdl/tests/clock_filter_tb.sv "$top"
    vvp "$work/filter_tb"
done
# Decode the UART stream, checking the historical sample fields, counters,
# peer data and SFD ring, not only the serial frame length.
python3 tools/ntpperf/test_uart_load.py
