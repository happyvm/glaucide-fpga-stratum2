#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract the registered read and update from the reviewed generated server."""
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SERVER = '9f142f7750ca193097b9071bf6ea45836790ab3ba60c193f739f0c15b6a56771'


def extract(top):
    unit, = re.findall(r'^module arty_top_core_server\(.*?^endmodule\n', top.read_text(), re.M | re.S)
    if sha256(unit.encode()).hexdigest() != SERVER:
        raise ValueError('review the extracted state priorities before changing the server')
    fields = 'st hash_ready bix bucket_ready rlq'.split()
    declarations = 'is_wait done combine sec word_rd same cnt unl allowed cnt_n word_n'.split()
    lines = unit.splitlines()

    def select(pattern):
        line, = [line for line in lines if re.fullmatch(pattern, line)]
        return line

    fragment = [select(r'  reg .*\b' + k + ' = .*;') for k in fields]
    fragment += [select('  assign ' + k + ' = .*;') for k in declarations]
    fragment += ['    always @(posedge clk_net) begin', '      if (rst_net) begin']
    fragment += [select('      ' + k + ' <= 0;') for k in fields]
    fragment += ['      end else begin', '        st <= early_state;']
    start = lines.index('      hash_ready <= bucket_ready;')
    fragment += lines[start:start+5]
    fragment += [select('      rlq <= word_rd;'), '      if (take_m) begin',
                 select("        bucket_ready <= 1'b0;"),
                 select("        hash_ready <= 1'b0;"), '      end']
    # Preserve the priority of all assignments to st after the decision.
    start = lines.index('      if ((done & valid_w)) begin')
    tail = lines[start:lines.index('  assign is_idle = (st == 3\'h0);')]
    fragment += [s for s in tail if '<=' not in s or 'st <=' in s or 'rl[bix]' in s]
    text = '\n'.join(fragment).replace('rl[bix] <= word_n;', 'if (bix == address) slot <= word_n;')
    text = text.replace('word_rd = rl[bix];', 'word_rd = bix == address ? slot : other;')
    return (HERE/'bucket.sv').read_text().replace('// GENERATED', text)


def run(root, name, model, mode, expect):
    work = root/name
    work.mkdir(parents=True)
    (work/'model.sv').write_text(model)
    (work/'run.sby').write_text(f"""[options]
mode {mode}
depth {24 if mode == 'cover' else 6}
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire model.sv
prep -top bucket
[files]
model.sv
""")
    proc = subprocess.run(['sby', 'run.sby'], cwd=work, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT, text=True, timeout=120)
    if proc.returncode != (2 if expect == 'FAIL' else 0) or not (work/'run'/expect).is_file():
        raise RuntimeError(proc.stdout[-1400:])
    result = (work/'run'/expect).read_text()
    if mode == 'cover' and result.count('reached cover statement') != 4:
        raise ValueError('missing cover')
    if mode == 'bmc' and not (work/'run/engine_0/trace.vcd').is_file():
        raise ValueError('missing counterexample')
    print(name, expect if mode != 'bmc' else 'rejected', flush=True)


def main(top, root):
    model = extract(top)
    for mode in ('prove', 'cover'):
        run(root, mode, model, mode, 'PASS')
    for name, old, new in [
            ('early', 'hash_ready <= bucket_ready;', 'hash_ready <= bucket_ready | combine;'),
            ('repeat', "st <= (go ? 3'b010 : 3'b000);", "st <= 3'b100;"),
            ('wrong-slot', 'if (bix == address) slot', 'if (bix != address) slot'),
            ('stale-read', 'rlq <= word_rd;', 'rlq <= rlq;')]:
        if model.count(old) != 1:
            raise ValueError(old)
        run(root, name, model.replace(old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
