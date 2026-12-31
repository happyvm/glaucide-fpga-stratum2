#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Decompose the IPv4 checksum proof at the common pre-fold sum."""
from pathlib import Path
import subprocess
import sys

STAGES = [
    ('sum', "(* keep *) wire checked = words == csum_fold_acc_i1 && words[31:20] == 0;"),
    ('fold', "(* keep *) wire checked = f2[15:0] == 16'hffff;"),
]


def main(generator, work):
    work.mkdir(parents=True)
    source = subprocess.check_output([generator, 'ipv4_hdr_equiv'], text=True)
    for name, check in STAGES:
        rtl = source
        if name == 'fold':
            # Only replace the definitions after proving the cut invariant.
            lines = rtl.splitlines()
            for signal in ('words', 'csum_fold_acc_i1'):
                definition, = [s for s in lines if s.startswith('  assign ' + signal + ' = ')]
                rtl = rtl.replace(definition, '  assign ' + signal + ' = {12\'b0, arbitrary_sum};')
            rtl = rtl.replace('  input clk,', '  input [19:0] arbitrary_sum,\n  input clk,')
        rtl = rtl.replace('endmodule', check + '\nendmodule')
        script = ('read_verilog -sv -noautowire stage.sv; prep -top ipv4_hdr_equiv; '
                  'sat -prove checked 1 -timeout 80')
        for change in (False, True):
            model = rtl
            if change:
                old, new = ((' + {{16{1\'b0}}, total}', " + 32'b0") if name == 'sum'
                            else ('(~sl0[15:0])', 'sl0[15:0]'))
                if old not in rtl:
                    raise ValueError(old)
                model = rtl.replace(old, new, 1)
            (work/'stage.sv').write_text(model)
            proc = subprocess.run(['yosys', '-p', script], cwd=work, text=True, timeout=100,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            expected = 'model found: FAIL' if change else 'no model found: SUCCESS'
            (work/f'{name}-{change}.log').write_text(proc.stdout)
            if proc.returncode or 'SAT proof finished - ' + expected not in proc.stdout:
                raise RuntimeError(proc.stdout[-600:])
            print(name, 'rejected' if change else 'PASS', flush=True)
        (work/f'{name}.sv').write_text(rtl)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
