#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Induct over payload integrity and remaining service of both UDP emitters."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run(stage, unit, model, task, fault=False):
    stage.mkdir(parents=True)
    (stage/'unit.sv').write_text(model)
    (stage/'test.sby').write_text(f"""[options]
mode {task}
depth {4 if task == 'prove' else 16}
timeout 150
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire unit.sv
prep -top {unit}
[files]
unit.sv
""")
    with (stage/'log').open('w') as stream:
        result = subprocess.run(['sby', 'test.sby'], cwd=stage, stdout=stream, stderr=subprocess.STDOUT)
    verdict = stage/'test'/('FAIL' if fault else 'PASS')
    if result.returncode != (2 if fault else 0) or not verdict.is_file():
        raise ValueError((stage/'log').read_text()[-500:])
    if task == 'cover' and verdict.read_text().count('reached cover statement') != 4:
        raise ValueError('missing cover')
    print(stage.name, 'rejected' if fault else 'PASS', flush=True)


def main(top, work):
    text = top.read_text()
    for family in ('4', '6'):
        unit = 'arty_top_core_udp'+family+'_tx'
        rtl, = re.findall(r'^module '+unit+r'\(.*?(?=^endmodule$)', text, re.S | re.M)
        model = rtl + (HERE/'udp.svh').read_text()
        run(work/(family+'prove'), unit, model, 'prove')
        run(work/(family+'cover'), unit, model, 'cover')
        for name, old, new in [
            ('write', 'mem[n[6:2]] <= masked;', 'mem[n[6:2]] <= payload_data[37:6];'),
            ('read', 'mem[sl0[6:2]]', "mem[sl0[6:2] ^ 5'd1]"),
            ('stall', 'if (send_o) begin', 'if (is_out) begin'),
            ('wait', "st <= 3'b101;", "st <= 3'b100;"),
        ]:
            if model.count(old) != 1:
                raise ValueError(old)
            run(work/(family+name), unit, model.replace(old, new), 'bmc', True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
