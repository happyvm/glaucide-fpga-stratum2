#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Single-clock progress and data-order checks on the emitted TX datapath."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def check(work, name, model, mode, witnesses=0):
    work.mkdir(parents=True)
    (work/'dut.sv').write_text(model)
    (work/'check.sby').write_text(f"""[options]
mode {mode}
depth 75
{'aigsmt z3' if mode == 'prove' else ''}
[engines]
{'abc pdr' if mode == 'prove' else 'smtbmc z3'}
[script]
read_verilog -formal -sv -noautowire dut.sv
prep -top {name}
[files]
dut.sv
""")
    with (work/'run.log').open('w') as stream:
        result = subprocess.run(['sby', 'check.sby'], cwd=work, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=240)
    status = 'FAIL' if mode == 'bmc' else 'PASS'
    report = work/'check'/status
    if result.returncode != (2 if status == 'FAIL' else 0) or not report.exists():
        raise ValueError((work/'run.log').read_text()[-900:])
    if witnesses and report.read_text().count('reached cover statement') != witnesses:
        raise ValueError('missing cover')
    print(name, work.name, 'rejected' if status == 'FAIL' else 'PASS', flush=True)


def main(top, work):
    text = top.read_text()
    for module, monitor, faults in [
        ('arty_top_core_tx_path_unpack', 'unpack', [
            ('end', 'last & final_byte', 'last | final_byte'),
            ('byte', 'data[31:24]', 'data[30:23]'),
            ('progress', 'out_valid = send;', "out_valid = 1'b0;")]),
        ('arty_top_mii_tx', 'mii', [
            ('distance', 'distance <= 41', 'distance <= 40'),
            ('idle', "cnt <= (cnt - 5'h1);", 'cnt <= cnt;'),
            ('stall', 'if (pre_lo) begin', "if (1'b0) begin")]),
    ]:
        rtl, = re.findall('^module ' + module + r'\(.*?(?=^endmodule$)', text, re.S | re.M)
        model = rtl + (HERE/(monitor+'.svh')).read_text()
        folder = work/monitor
        check(folder/'prove', module, model, 'prove')
        check(folder/'cover', module, model, 'cover', 3 + rtl.count('cover ('))
        for label, src, dst in faults:
            if model.count(src) != 1:
                raise ValueError(src)
            check(folder/label, module, model.replace(src, dst), 'bmc')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
