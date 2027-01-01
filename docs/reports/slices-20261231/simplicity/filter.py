#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Study the lifetime of the serial product and the jitter sum in ClockFilter."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'selection'))
from equivalence import require, transition, yosys

OUTPUTS = {'stats_data': 453, 'stats_valid': 1, 'samples_ready': 1, 'miss_ready': 1}


def candidate(source):
    # Begin the sum after ageing, before ranking. Keep the S_JACC clock.
    zero = "80'b" + '0'*80
    for old, new in [
        ("  reg [79:0] jsum = 80'h0;", ''),
        ('      jsum <= 0;', ''),
        ('        jsum <= ' + zero + ';', ''),
        ("if ((s_age & age_done)) begin\n        st <= 4'b0100;",
         "if ((s_age & age_done)) begin\n        macc <= 0;\n        st <= 4'b0100;"),
        ('        macc <= ' + zero + ";\n        mk <= 1'b1;", "        mk <= 1'b1;"),
        ('        jsum <= (jsum + macc);', ''),
        ('        dv <= jsum;', '        dv <= macc;'),
    ]:
        require(source.count(old) == 1, old)
        source = source.replace(old, new)
    require('jsum' not in source, 'unhandled use of jsum')
    return source


def relation(side):
    common = 'Q_' if side == 'Q' else 'gold_D_'
    st, mk, js = (common + k for k in ('st', 'mk', 'jsum'))
    old, new = (f'{label}_{side}_macc' for label in ('gold', 'trial'))
    return f"""(
        ({st} == 1) ? ({js} == 0) :
        ({st} == 3 || ({st} == 2 && !{mk})) ? ({js} == 0 && {old} == {new}) :
        ({st} == 7 || ({st} == 2 && {mk})) ? ({js} + {old} == {new}) :
        (({st} >= 4 && {st} <= 6) || {st} == 8) ? ({js} == {new}) : 1'b1
    )"""


def compare(top, work):
    work.mkdir()
    source = top.read_text().split('module arty_top_core_sync_engine_filter(')[1]
    source = '(' + source.split('endmodule', 1)[0] + 'endmodule\n'
    prove(work, source, candidate(source))


def prove(work, source, proposed, *, split_states=False):
    """Compare two filter bodies using the same inductive state relation."""
    state, ports = transition(work, 'gold', 'module gold'+source, expected_outputs=OUTPUTS)
    trial, new_ports = transition(work, 'trial', 'module trial'+proposed, expected_outputs=OUTPUTS)
    require(state.pop('jsum') == state['macc'] == 80 and state == trial, 'state')
    require({k:v for k,v in ports.items() if k not in ('D_jsum', 'Q_jsum')} == new_ports, 'ports')
    for label, count in [('gold', 2), ('trial', 1)]:
        cells = json.loads((work / f'{label}.json').read_text())['modules'][label]['cells']
        adds = [c for c in cells.values() if c['type'] == '$add' and len(c['connections']['Y']) == 80]
        require(len(adds) == count, '80-bit adders')
    inputs, wires, equal = [], [], []
    connections = {'gold': [], 'trial': []}
    for name, (direction, width) in ports.items():
        labels = ('gold', 'trial') if name in new_ports else ('gold',)
        for label in labels:
            signal = label+'_'+name if direction == 'output' or name == 'Q_macc' else name
            connections[label].append(f'.{name}({signal})')
            if direction == 'output':
                wires.append(f'wire [{width-1}:0] {signal};')
            elif label == 'gold' or name == 'Q_macc':
                inputs.append(f'input [{width-1}:0] {signal}')
        if direction == 'output' and name not in ('D_macc', 'D_jsum'):
            equal.append(f'gold_{name} == trial_{name}')
    equal.append(relation('D'))
    wrapper = ['module check(' + ', '.join(inputs) + ', output ok);', *wires]
    for label, args in connections.items():
        wrapper.append(f'{label} u_{label}(' + ', '.join(args) + ');')
    wrapper.extend(['assign ok = !' + relation('Q') + ' || (' + ' &&\n'.join(equal) + ');', 'endmodule'])
    (work / 'check.v').write_text('\n'.join(wrapper))
    if split_states:
        require(state['st'] == 4, 'expected a four-bit phase')
        # Partition the whole state space, including both unused encodings.
        queries = '; '.join(f'sat -verify -timeout 45 -prove ok 1 -set Q_st {i} -show Q_st,ok'
                            for i in range(16))
    else:
        queries = 'sat -verify -timeout 90 -prove ok 1 -show Q_st,ok'
    yosys(work, 'read_json gold_step.json; read_json trial_step.json; read_verilog check.v; '
                'hierarchy -check -top check; flatten; opt -full; check -assert; '
                + queries)
    print(f'PASS {sum(state.values())+80} -> {sum(trial.values())} state bits, '
          '456 output bits, arbitrary inputs and reset')


if __name__ == '__main__':
    compare(*map(Path, sys.argv[1:]))
