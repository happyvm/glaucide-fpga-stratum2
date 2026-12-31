#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all legal tail positions and stalls by SAT on the generated state updates."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
SCRIPT = """
read_verilog -sv -noautowire stage.sv
hierarchy -top arty_top_core_client
proc
delete -output w:*
setattr -unset init w:*
opt_clean -purge
memory_map
opt -full
sat -timeout 100 -seq 2 -prove-skip 1 -prove checked 1
"""


def main(top, work):
    client, = re.findall(r'^module arty_top_core_client\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    model = client + (HERE/'tail.svh').read_text()
    for signal in ('s_v6', 'cmac'):
        driver, = re.findall(r'^  assign ' + signal + ' = .*?;$', model, re.M)
        model = model.replace(driver, f'  assign {signal} = $anyconst;')
    for name, old, new in [
        ('reference', 'assign w_sent =', 'assign w_sent ='),
        ('early', "length - 7'h4", "length - 7'h8"),
        ('stall', 'if (send_p) begin', 'if (is_pay) begin'),
        ('resume', "st <= (is_sign ? 4'b1001", "st <= (is_sign ? 4'b0000"),
        ('delay', "assign round_last = (aes_round == 4'ha", "assign round_last = (aes_round == 4'h9"),
    ]:
        if model.count(old) != 1:
            raise ValueError((name, model.count(old)))
        run = work/name
        run.mkdir(parents=True)
        (run/'stage.sv').write_text(model.replace(old, new))
        with (run/'log').open('w') as stream:
            r = subprocess.run(['yosys', '-p', SCRIPT], cwd=run, stdout=stream, stderr=subprocess.STDOUT)
        verdict = 'no model found: SUCCESS' if name == 'reference' else 'model found: FAIL'
        if r.returncode or 'SAT proof finished - ' + verdict not in (run/'log').read_text():
            raise ValueError((run/'log').read_text()[-500:])
        print(name, 'PASS' if name == 'reference' else 'rejected', flush=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
