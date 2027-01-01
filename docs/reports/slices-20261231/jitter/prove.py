#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Induct over both complete selectors, after removing assertion-only state."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'selection'))
from equivalence import separate, require, transition, yosys


def prove(before, after, out):
    out.mkdir(parents=True, exist_ok=True)
    for name in ('arty_top_board.v', 'arty_reset.v', 'files.f'):
        if (before/name).exists() or (after/name).exists():
            require((before/name).read_bytes() == (after/name).read_bytes(), name)
    context, a = separate(before/'arty_top.v')
    other, b = separate(after/'arty_top.v')
    require(context == other, 'other generated logic changed')
    gold, ports = transition(out,'gold','module gold'+a)
    trial, new = transition(out,'trial','module trial'+b)
    # opt_clean drops the four 64-bit witnesses with assertions disabled.
    old = {f'jit{i}' for i in range(4)}
    for i in range(4):
        require(gold[f'jit{i}']==64, 'original jitter width')
    def rewrite(name, info):
        if name.split('_',1)[-1] in old and name.startswith(('D_', 'Q_')):
            return name.replace('_jit','_jcode'), (info[0],35)
        return name, info
    require(trial == {**{k:v for k,v in gold.items() if k not in old},
                      **{f'jcode{i}':35 for i in range(4)}}, 'state')
    require(new == dict(rewrite(k,v) for k,v in ports.items()), 'interface')
    inputs, wires, equal, baseline, candidate = [], [], [], [], []
    for name,(direction,width) in ports.items():
        if direction == 'input':
            inputs.append(f'input [{width-1}:0] {name}')
            baseline.append(f'.{name}({name})')
            if name[2:] not in old:
                candidate.append(f'.{name}({name})')
        else:
            wires.append(f'wire [{width-1}:0] a_{name}, b_{name};')
            baseline.append(f'.{name}(a_{name})')
            if name[2:] in old:
                continue
            candidate.append(f'.{name}(b_{name})')
            equal.append(f'a_{name} == b_{name}')
    for i in range(4):
        candidate.append(f'.Q_jcode{i}(compress(Q_jit{i}))')
        candidate.append(f'.D_jcode{i}(packed_d{i})')
        wires.append(f'wire [34:0] packed_d{i};')
        equal.append(f'packed_d{i} == compress(a_D_jit{i})')
    body = ['module check('+', '.join(inputs)+', output ok);',
            'function [34:0] compress(input [63:0] x);',
            'compress = {|x[63:34], x[33:0]}; endfunction', *wires,
            'gold a('+', '.join(baseline)+');', 'trial b('+', '.join(candidate)+');',
            'assign ok = '+' &&\n'.join(equal)+';', 'endmodule']
    (out/'check.v').write_text('\n'.join(body))
    yosys(out,'read_json gold_step.json; read_json trial_step.json; read_verilog -sv check.v; '
              'hierarchy -check -top check; proc; flatten; opt -full; check -assert; '
              'sat -verify -timeout 120 -prove ok 1 -show ok,Q_st')
    print(f'PASS {out.name} state={sum(gold.values())}->{sum(trial.values())} outputs=511')


if __name__ == '__main__':
    ref, work = map(Path,sys.argv[1:3])
    for profile in sys.argv[3:] or ['native','plain','rtl','full','sfd']:
        a,b = ref/'verify'/profile,work/profile
        if profile == 'sfd':
            a,b = ref/'synth/rtl',work/'synth/rtl'
        prove(a,b,work/'proof'/profile)
