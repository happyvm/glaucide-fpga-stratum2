#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Demand a failing assertion and VCD for each local mutant of the DUT."""
from pathlib import Path
import re
import sys
from run import execute


def main(work):
    src = (work/'dut.sv').read_text()
    faults = [
        ('missing_start', r'assign early = [^;]+;', 'assign early = is_pre | ((is_lo|is_hi) & (len <= 2));'),
        ('early_boundary', r'assign early = [^;]+;', 'assign early = start | is_pre | ((is_lo|is_hi) & (len < 2));'),
        ('damaged_tail', r'assign early = [^;]+;', 'assign early = start | is_pre | is_lo | is_hi;'),
        ('resume_inside', r'assign silent = [^;]+;', 'assign silent = cut;'),
        ('next_frame', r'assign silent = [^;]+;', 'assign silent = cut | muted;'),
        ('txd_leak', r'assign txd = o_txd;', "assign txd = muted ? 4'hd : o_txd;"),
        ('lost_sfd', r"o_sfd <= 1'b1;", 'o_sfd <= !silent;'),
        ('ready_stall', r'assign frames_ready = [^;]+;', 'assign frames_ready = take_c & frames_valid & !muted;'),
        ('reset', r'if \(rst_tx\) begin', 'if (rst_tx && !muted) begin'),
    ]
    for name, old, new in faults:
        root = work/'mutants'/name
        root.mkdir(exist_ok=True, parents=True)
        changed, count = re.subn(old, new, src)
        if count != 1 or changed == src:
            raise ValueError(f'{name} source mismatch')
        (root/'dut.sv').write_text(changed)
        for file in ('clean.sv', 'compare.sv', 'mute.sby'):
            (root/file).write_bytes((work/file).read_bytes())
        task = execute(root, 'bad')
        log = (root/'bad.log').read_text()
        if 'assertion' not in log.lower() or not (task/'engine_0/trace.vcd').is_file():
            raise ValueError(f'{name} missing counterexample')
        print(name, 'detected', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
