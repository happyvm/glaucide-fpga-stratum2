#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check round robin, masked service opportunities and per-frame payload integrity."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run(work, name, model, task, expected='PASS'):
    work.mkdir(parents=True)
    (work/'unit.sv').write_text(model)
    (work/'arb.sby').write_text(f"""[options]
mode {task}
depth 20
timeout 90
[engines]
{'abc pdr' if task == 'prove' else 'smtbmc z3'}
[script]
read_verilog -formal -sv -noautowire unit.sv
prep -top {name}
[files]
unit.sv
""")
    with (work/'run.log').open('w') as stream:
        r = subprocess.run(['sby', 'arb.sby'], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    result = work/'arb'/expected
    if r.returncode != (0 if expected == 'PASS' else 2) or not result.is_file():
        raise ValueError((work/'run.log').read_text()[-500:])
    if task == 'cover' and result.read_text().count('reached cover statement') != 4:
        raise ValueError('lost witness')
    print(name, work.name, 'PASS' if expected == 'PASS' else 'rejected', flush=True)


def main(top, work):
    rtl = top.read_text()
    for unit in ('uarb4', 'uarb6', 'arb4', 'arb6'):
        name = 'arty_top_core_' + unit
        module, = re.findall(r'^module ' + name + r'\(.*?(?=^endmodule$)', rtl, re.M | re.S)
        source = '`undef FORMAL\n' + module + (HERE/'arbiter.svh').read_text().replace('UDP', "1'b" + str(int(unit[0] == 'u')))
        for task in ('prove', 'cover'):
            run(work/unit/task, name, source, task)
        for label, old, new in [
            ('rotation', 'rr <= s1;', 'rr <= rr;'),
            ('mix', 'assign payload_data = ob;', 'assign payload_data = p0_data;'),
            ('reservation', '(~reserve)', "1'b1"),
        ]:
            if source.count(old) != 1:
                raise ValueError((name, old))
            run(work/unit/label, name, source.replace(old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
