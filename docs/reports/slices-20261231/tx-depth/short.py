#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative control. A single word ending the request must break the depth proof."""
from pathlib import Path
import re
import subprocess
import sys
from prove import build

source, work = map(Path, sys.argv[1:])
build(source, 'ntp', work)
sv = work/'test.sv'
line = 'assume(!rp_tx_valid || !rp_tx_data[1] || stage_rm==3);'
if sv.read_text().count(line) != 1:
    raise ValueError('missing source contract')
sv.write_text(sv.read_text().replace(line, 'assume(!rp_tx_valid || rp_tx_data[1]);'))
(work/'early.sby').write_text("""[options]
mode bmc
depth 12
[engines]
smtbmc z3
[script]
read_verilog dut.v
read_verilog -formal -sv test.sv
prep -top test -flatten
[files]
dut.v
test.sv
""")
with (work/'negative.log').open('w') as stream:
    result = subprocess.run(['sby','early.sby'], cwd=work, stdout=stream, stderr=subprocess.STDOUT, timeout=100)
log = (work/'negative.log').read_text()
if 'DONE (FAIL, rc=2)' not in log or result.returncode != 2:
    raise ValueError('expected a counterexample')
hits = re.findall(r'summary: +failed assertion .*?at test.sv:(\d+)\..*? step (\d+)', log)
if not hits or not any('!rm_rx_valid || !rm_tx_valid' in sv.read_text().splitlines()[int(n)-1]
                       for n, _ in hits):
    raise ValueError('wrong counterexample')
print('PASS one-word negative control, rm overlaps at step', min(int(step) for _, step in hits))
