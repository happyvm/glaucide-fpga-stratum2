#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the SYS reference from the synchronized event to the restart guard."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def run(work, model, task, expected='PASS'):
    work.mkdir(parents=True)
    (work/'store.sv').write_text(model)
    (work/'cadence.sby').write_text(f"""[options]
mode {task}
depth {3 if task == 'prove' else 14}
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire store.sv
hierarchy -top arty_top_core_tx_path_store
proc
delete -output w:*
cutpoint w:tick w:wr w:commit w:word_pos w:cookie_wr w:cookie_rd w:target_head w:timestamp
opt_clean -purge
prep -top arty_top_core_tx_path_store
[files]
store.sv
""")
    with (work/'run.log').open('w') as stream:
        result = subprocess.run(['sby', 'cadence.sby'], cwd=work, stdout=stream, stderr=subprocess.STDOUT, timeout=100)
    verdict = work/'cadence'/expected
    if result.returncode != (0 if expected == 'PASS' else 2) or not verdict.exists():
        raise ValueError((work/'run.log').read_text()[-800:])
    if task == 'cover' and verdict.read_text().count('reached cover statement') != 9:
        raise ValueError('lost witness')
    print(work.name, 'PASS' if expected == 'PASS' else 'rejected', flush=True)


def main(top, work):
    store, = re.findall(r'^module arty_top_core_tx_path_store\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    model = '`undef FORMAL\n' + store + (HERE/'cadence.svh').read_text().replace(
        'endmodule', (HERE/'head.svh').read_text() + 'endmodule')
    for task in ('prove', 'cover'):
        run(work/task, model, task)
    for name, old, new in [
        ('head', 'lag_head <= baseline[cookie_rd[5:0]];', 'lag_head <= baseline[cookie_wr[5:0]];'),
        ('threshold', "elapsed > 64'h35a", "elapsed >= 64'h35a"),
        ('compare', "drift >= 18'h9", "drift >= 18'h8"),
        ('bias', "lag - 18'h3", "lag - 18'h2"),
        ('restart', 'recovery <= 400;', 'recovery <= 399;'),
        ('anchor', 'last_tick_lag <= lag;', 'last_tick_lag <= 0;'),
        ('stop', "quiet == 3'h7", "quiet == 3'h6"),
    ]:
        if model.count(old) != 1:
            raise ValueError(old)
        run(work/name, model.replace(old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
