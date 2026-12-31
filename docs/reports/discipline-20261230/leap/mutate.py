#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Corrupt copies of the loop and require a specific failure at each observation."""
from pathlib import Path
import subprocess
import sys
import tempfile

from replay import extract


def main():
    source = Path(sys.argv[1]).read_text()
    cases = (
        ('notification',
         'assign leaps_data = time_rw[15:0];',
         "assign leaps_data = time_rw[15:0] ^ 16'h0800;",
         'Notification did not immediately inhibit the stale PI result'),
        ('command',
         'assign out_data = {{trim, step}, pulse};',
         "assign out_data = {{trim, step ^ {95'd0, step == 96'hffffffff0000000000000000}}, pulse};",
         'Bad received pulse'),
        ('status',
         'assign out_sy = (current & sy);',
         'assign out_sy = sy;',
         'Stale synchronization or repeated LI'),
        ('consumed',
         "assign enabled = (1'h1 & ((~consumed) | (boundary != consumed_boundary)));",
         "assign enabled = 1'b1;",
         'Stale synchronization or repeated LI'),
    )
    with tempfile.TemporaryDirectory() as work:
        top = Path(work) / 'copy.v'
        for name, old, new, diagnostic in cases:
            if source.count(old) != 1:
                raise RuntimeError(f'unexpected number of {old} assignments')
            top.write_text(source.replace(old, new))
            exe = extract(top, Path(work), False)
            proc = subprocess.run(['vvp', str(exe), '+li=1', '+phase=3', '+ticks=25684'],
                                  text=True, capture_output=True, timeout=30)
            if proc.returncode != 1 or f': {diagnostic}\n' not in proc.stdout:
                raise RuntimeError(name + '\n' + proc.stdout + proc.stderr)
            print(name, 'detected', flush=True)


if __name__ == '__main__':
    main()
