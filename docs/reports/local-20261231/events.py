#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check both four-entry CDC FIFOs and the receive-event read enable."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def test(path, unit, module, task, expected='PASS', witnesses=4):
    path.mkdir(parents=True)
    (path/'stage.sv').write_text(module)
    (path/'events.sby').write_text(f"""[options]
multiclock on
mode {task}
{"aigsmt z3" if task == "prove" else ""}
depth 60
[engines]
{'abc pdr' if task == 'prove' else 'smtbmc z3'}
[script]
read_verilog -formal -sv -noautowire stage.sv
prep -top {unit}
[files]
stage.sv
""")
    with (path/'run.log').open('w') as log:
        proc = subprocess.run(['sby', 'events.sby'], cwd=path, stdout=log, stderr=subprocess.STDOUT, timeout=160)
    if proc.returncode != (0 if expected == 'PASS' else 2) or not (path/'events'/expected).exists():
        raise RuntimeError((path/'run.log').read_text()[-1400:])
    if task == 'cover' and (path/'events/PASS').read_text().count('reached cover statement') != witnesses:
        raise ValueError('missing witness')
    print(unit, path.name, 'rejected' if expected == 'FAIL' else 'PASS', flush=True)


def main(top, work):
    text = top.read_text()
    for name, write, read in [('ev', 'clk_rx', 'clk'), ('cred', 'clk', 'clk_rx')]:
        unit = 'arty_top_core_rx_path_' + name
        rtl, = re.findall(r'^module '+unit+r'\(.*?(?=^endmodule$)', text, re.S | re.M)
        monitor = (HERE/'events.svh').read_text().replace('WCLK', write).replace('RCLK', read)
        model = rtl + monitor
        for task in ('prove', 'cover'):
            test(work/name/task, unit, model, task)
        for label, src, dst in [
            ('empty', '((~empty) & out_ready)', 'out_ready'),
            ('full', '(inp_valid & (~full))', 'inp_valid'),
            ('data', 'out_data = mem[rbin[1:0]]', 'out_data = ~mem[rbin[1:0]]'),
        ]:
            if model.count(src) != 1:
                raise ValueError(src)
            test(work/name/label, unit, model.replace(src, dst), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
