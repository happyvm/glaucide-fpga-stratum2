#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Does the selector distinguish jitters with the same low bits and overflow?"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'selection'))
from equivalence import require, separate, transition, yosys


def compare(top, work):
    work.mkdir()
    _, source = separate(top)
    state, ports = transition(work, 'selector', 'module selector' + source)
    jitter = {f'jit{i}' for i in range(4)}
    require(all(state[word] == 64 for word in jitter), 'jitter width')
    inputs, wires, equal = [], [], []
    original, reduced = [], []
    for name, (direction, width) in ports.items():
        if direction == 'input':
            inputs.append(f'input [{width-1}:0] {name}')
            original.append(f'.{name}({name})')
            other = f'project({name})' if name.removeprefix('Q_') in jitter else name
            reduced.append(f'.{name}({other})')
        else:
            wires.append(f'wire [{width-1}:0] a_{name}, b_{name};')
            original.append(f'.{name}(a_{name})')
            reduced.append(f'.{name}(b_{name})')
            if name.removeprefix('D_') in jitter:
                equal.append(f'project(a_{name}) == project(b_{name})')
            else:
                equal.append(f'a_{name} == b_{name}')
    for keep_flag in [True, False]:
        # A representative of the equivalence class, extended back to 64 bits.
        flag = '(|x[63:34])' if keep_flag else "1'b0"
        wrapper = ['module check(' + ', '.join(inputs) + ', output ok);',
                   'function [63:0] project(input [63:0] x);',
                   "project = {29'd0, " + flag + ', x[33:0]}; endfunction', *wires,
                   'selector a(' + ', '.join(original) + ');',
                   'selector b(' + ', '.join(reduced) + ');',
                   'assign ok = ' + ' &&\n'.join(equal) + ';', 'endmodule']
        name = 'flag' if keep_flag else 'truncated'
        (work / f'{name}.v').write_text('\n'.join(wrapper))
        verdict = 'verify' if keep_flag else 'falsify'
        yosys(work, f'read_json selector_step.json; read_verilog -sv {name}.v; '
                    'hierarchy -check -top check; proc; flatten; opt -full; check -assert; '
                    f'sat -{verdict} -timeout 90 -prove ok 1 -show ok')
    print(f'PASS {sum(state.values())} state bits, 511 output bits, '
          '34+1 projection preserved, low 34 alone rejected')


if __name__ == '__main__':
    compare(*map(Path, sys.argv[1:]))
