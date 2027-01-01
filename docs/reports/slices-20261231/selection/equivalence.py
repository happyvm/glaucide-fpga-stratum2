#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One-step inductive equivalence for the two generated NTP selectors."""
import json
from pathlib import Path
import subprocess
import sys


def require(test, message):
    if not test:
        raise ValueError(message)


def yosys(work, script):
    subprocess.run(['yosys', '-Q', '-p', script], cwd=work, check=True)


def transition(work, label, text, *, expected_outputs=None):
    # Cut all positive-edge FFs after expanding the memories.
    # Check the base case against actual Verilog initializers before cutting.
    (work / f'{label}.v').write_text(text)
    yosys(work, f'read_verilog {label}.v; proc; memory_map; opt_clean; write_json {label}.json')
    module = json.loads((work / f'{label}.json').read_text())['modules'][label]
    ports = module['ports']
    clock = ports['clk_sync'] if 'clk_sync' in ports else ports['clk']
    outputs = {p: len(v['bits']) for p, v in ports.items() if v['direction'] == 'output'}
    if expected_outputs is None:
        expected_outputs = {'selected_data': 509, 'selected_valid': 1, 'stats_ready': 1}
    require(outputs == expected_outputs, 'outputs')
    names = {tuple(net['bits']): name for name, net in module['netnames'].items()
             if not net['hide_name']}
    state = {}
    for key, cell in list(module['cells'].items()):
        if cell['type'] != '$dff':
            continue
        pins = cell['connections']
        require(pins['CLK'] == clock['bits'] and
                int(cell['parameters']['CLK_POLARITY'], 2) == 1, 'clock')
        name = names[tuple(pins['Q'])]
        width = len(pins['Q'])
        init = module['netnames'][name]['attributes'].pop('init')
        require(init == '0' * width, f'initial state {name}')
        name = name.replace('[', '_').replace(']', '')
        require(name not in state, f'duplicate {name}')
        state[name] = width
        for pin, direction in [('Q', 'input'), ('D', 'output')]:
            port = pin + '_' + name
            require(port not in ports, port)
            ports[port] = dict(direction=direction, bits=pins[pin])
        del module['cells'][key]
    (work / f'{label}_step.json').write_text(json.dumps({'modules': {label: module}}))
    return state, {p: (v['direction'], len(v['bits'])) for p, v in ports.items()}


SHARING = {
    'cluster': ('acc', 70, 'jj', 95),
    'rem': ('dr', 34, 'sr', 39),
    'square': ('sq', 68, 'maxs', 70),
}


def relation(kind, side):
    removed, _, shared, _ = SHARING[kind]
    common = 'Q_' if side == 'Q' else 'gold_D_'
    st, ms = common + 'st', common + 'ms'
    extra = common + removed
    old, new = (f'{label}_{side}_{shared}' for label in ('gold', 'trial'))
    if kind == 'cluster':
        return (f"(({st} != 5 || {extra} == {new}[69:0]) && "
                f"({st} < 9 || {st} > 13 || {old} == {new}))")
    if kind == 'rem':
        division = f'({st} == 10 || {st} == 13 || {st} == 14)'
        return (f"((!{division} || {extra} == {new}[33:0]) && "
                f"({st} != 15 || {old} == {new}))")
    # The multiplier input pipeline runs even when idle. Prove that ms
    # can select the saved square only in CMBM, after the square was written.
    square_live = f'(({st} == 11 && {ms} != 0) || {st} == 13 || {st} == 14)'
    return (f"(({ms} < 2 || {st} == 11) && "
            f"(({st} != 5 && {st} != 6) || {old} == {new}) && "
            f"(!{square_live} || {extra} == {new}[67:0]))")


def prove(work, before, after, kind):
    gold, ports = transition(work, 'gold', before)
    trial, new_ports = transition(work, 'trial', after)
    removed, width, shared, size = SHARING[kind]
    require(gold.pop(removed) == width and gold == trial and trial[shared] == size, 'state inventory')
    require({k: v for k, v in ports.items() if k not in ('Q_'+removed, 'D_'+removed)} == new_ports,
            'interface')
    # Identical current state except for the two registers under review.
    inputs, wires, equal = [], [], []
    connections = {'gold': [], 'trial': []}
    for name, (direction, width) in ports.items():
        labels = ['gold', 'trial'] if name in new_ports else ['gold']
        for label in labels:
            signal = label + '_' + name if direction == 'output' or name == 'Q_'+shared else name
            connections[label].append(f'.{name}({signal})')
            decl = f'{direction if direction == "input" else "wire"} [{width-1}:0] {signal}'
            if direction == 'input':
                if decl not in inputs:
                    inputs.append(decl)
            else:
                wires.append(decl + ';')
        if direction == 'output' and name not in ('D_'+removed, 'D_'+shared):
            equal.append(f'gold_{name} == trial_{name}')
    current = relation(kind, 'Q')
    equal.append(relation(kind, 'D'))
    wrapper = ['module check(' + ', '.join(inputs) + ', output ok);', *wires]
    for label, args in connections.items():
        wrapper.append(f'{label} u_{label}(' + ', '.join(args) + ');')
    wrapper.extend([f'assign ok = !{current} || (' + ' &&\n'.join(equal) + ');', 'endmodule'])
    (work / 'check.v').write_text('\n'.join(wrapper))
    yosys(work, 'read_json gold_step.json; read_json trial_step.json; read_verilog check.v; '
                'hierarchy -check -top check; flatten; opt -full; check -assert; '
                'sat -verify -timeout 90 -prove ok 1 -show Q_st,ok')
    print(f'PASS {len(trial)} common state words including {shared}, {sum(trial.values())} bits, '
          '511 interface bits, arbitrary inputs and reset')


def separate(path):
    text = path.read_text()
    marker = 'module arty_top_core_sync_engine_selection('
    if marker not in text:
        marker = 'module arty_top_core_sync_selection('
    head, tail = text.split(marker)
    module, rest = tail.split('endmodule', 1)
    return (head, marker, rest), '(' + module + 'endmodule\n'


if __name__ == '__main__':
    old, new, work = map(Path, sys.argv[1:4])
    kind, = sys.argv[4:] or ['cluster']
    work.mkdir()
    old_context, a = separate(old)
    new_context, b = separate(new)
    require(old_context == new_context, 'other generated logic changed')
    prove(work, 'module gold' + a, 'module trial' + b, kind)
