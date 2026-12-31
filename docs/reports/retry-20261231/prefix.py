#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One-step induction on the client's emitted prefix for constant peer families."""
from pathlib import Path
import re
import subprocess
import sys

from collect import once

HERE = Path(__file__).resolve().parent


def run(stage, model, base=False, fault=False):
    stage.mkdir(parents=True)
    (stage/'unit.sv').write_text(model)
    check = '-seq 1' if base else '-seq 2 -set-at 1 invariant 1 -prove-skip 1'
    script = f"""read_verilog -sv -noautowire unit.sv
hierarchy -top arty_top_core_client
proc
delete -output w:*
{'' if base else 'setattr -unset init w:*'}
opt_clean -purge
memory_map
opt -full
sat -timeout 90 {check} -prove invariant 1"""
    with (stage/'log').open('w') as stream:
        r = subprocess.run(['yosys', '-p', script], cwd=stage, stdout=stream, stderr=subprocess.STDOUT)
    expected = 'model found: FAIL' if fault else 'no model found: SUCCESS'
    log = (stage/'log').read_text()
    if r.returncode or 'SAT proof finished - '+expected not in log:
        raise ValueError(log[-500:])
    print(stage.name, 'rejected' if fault else 'PASS', flush=True)


def main(top, work):
    client, = re.findall(r'^module arty_top_core_client\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    for i in range(4):
        client = once(client, f'  input up{i}_v6,', '')
    pins = ''.join(f'  wire up{i}_v6 = $anyconst;\n' for i in range(4))
    client = once(client, '\n);\n', '\n);\n'+pins)
    client = once(client, "assign cmac = (key_id != 32'h0);", 'assign cmac = $anyconst;')
    model = client + (HERE/'prefix.svh').read_text()
    run(work/'base', model, base=True)
    run(work/'step', model)
    for name, old, new in [
        ('skip', "k <= (k + 7'b0000100);", "k <= (k + 7'b0001000);"),
        ('early', "assign at40 = (k == 7'h28);", "assign at40 = (k == 7'h24);"),
        ('silent', 'assign pay6_valid = send_p6;', 'assign pay6_valid = 0;'),
    ]:
        run(work/name, once(model, old, new), fault=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
