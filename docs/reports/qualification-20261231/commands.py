#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove a lower bound for commanded steps, from arbitrary synchronous state."""
import re
from pathlib import Path
import subprocess
import sys
import tempfile

WRAPPER = """
module commands(input clk_sync, rst_sync, rst,
    input [508:0] sv_rx_data, input sv_rx_valid, input [7:0] poll_log2,
    input [95:0] time_rw, input [15:0] leaps_rx_data,
    input leaps_rx_valid, leaps_tx_ready, input [7:0] raw_stratum,
    input [1:0] leap, clock_li, input [31:0] boundary, output checked);
  wire [95:0] servo_step, step;
  wire servo_pulse, step_en, sv_rx_ready, leaps_rx_ready, ssync, leaps_tx_valid;
  wire [31:0] trim;
  wire [2:0] state_o;
  wire [63:0] corrected;
  wire [7:0] stratum;
  wire [15:0] leaps_tx_data;
  wire [95:0] magnitude = step[95] ? -step : step;
  assign checked = !step_en || (magnitude > {64'd549755814,32'd0});
"""
SCRIPT = """
read_verilog -noautowire commands.v
hierarchy -check -top commands
proc
flatten
setattr -unset init w:*
opt -full
sat -timeout 60 -seq 2 -prove-skip 1 -prove checked 1
"""


def check(work, design, mutation=''):
    (work / 'commands.v').write_text(design)
    proc = subprocess.run(['yosys', '-p', SCRIPT], cwd=work, text=True,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=100)
    expected = 'model found: FAIL' if mutation else 'no model found: SUCCESS'
    if proc.returncode or 'SAT proof finished - ' + expected not in proc.stdout:
        raise RuntimeError(proc.stdout[-1600:])
    print(mutation + ' rejected' if mutation else 'PASS step magnitude > 549755814 ticks')


def main(top):
    source = top.read_text()
    design = WRAPPER
    for name in ('servo', 'leap_apply'):
        unit = 'arty_top_core_sync_engine_' + name
        instance, = re.findall(r'^  ' + unit + r' \w+\(.*?^  \);', source, re.M | re.S)
        design += instance + '\n'
    design += 'endmodule\n'
    for name in ('servo', 'leap_apply'):
        module, = re.findall(r'^module arty_top_core_sync_engine_' + name + r'\(.*?^endmodule$', source, re.M | re.S)
        design += module + '\n'
    with tempfile.TemporaryDirectory() as tmp:
        check(Path(tmp), design)
        for label, src, dst in [
            ('servo', 'if (do_step) begin', 'if (ev) begin'),
            ('leap', 'due ? delta : servo_step', "due ? 96'd0 : servo_step"),
        ]:
            if design.count(src) != 1:
                raise ValueError(src)
            check(Path(tmp), design.replace(src, dst), label)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
