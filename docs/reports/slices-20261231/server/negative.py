#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Ensure the induction test rejects incorrect buffer updates and output timing."""
from pathlib import Path
import subprocess
import sys
from extract import process
from equivalence import prove

BAD = {
    'writes': [('stale_word', 'cmac_b <= n_rb;', 'cmac_b <= cmac_b;'),
               ('lost_ready', 'assign send_o = (is_out & reply_ready);', 'assign send_o = is_out;')],
    'shared': [('wrong_half', 'k[2] ? cmac_c[31:0]', 'k[2] ? cmac_c[63:32]'),
               ('stale_t3', 'cmac_c <= {cmac_c[63:0], t3};', 'cmac_c <= cmac_c;')],
}


def check(gold, candidate, out, kind):
    out.mkdir()
    original = (candidate/'server.v').read_text()
    for name, old, bad in BAD[kind]:
        if original.count(old) != 1:
            raise ValueError(f'{name}: unexpected RTL')
        process({name: original.replace(old, bad)}, out)
        proof = out/(name+'-proof')
        try:
            prove(gold, out/name, proof, kind)
        except subprocess.CalledProcessError:
            if 'proof did fail' not in (proof/'proof.log').read_text():
                raise
            print('PASS rejected',name, flush=True)
        else:
            raise ValueError(f'{name}: expected counterexample')


if __name__ == '__main__':
    check(*map(Path,sys.argv[1:4]),sys.argv[4])
