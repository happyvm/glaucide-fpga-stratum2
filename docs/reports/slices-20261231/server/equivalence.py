#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""One-step induction on two generated servers. Memories remain paired."""
from pathlib import Path
import json
import subprocess
import sys


def require(test, message):
    if not test:
        raise ValueError(message)


def step(src, work, name):
    module = json.loads((src/'server.json').read_text())['modules']['server']
    ports = module['ports']
    outputs = {k: len(v['bits']) for k, v in ports.items() if v['direction'] == 'output'}
    require(outputs.get('reply_data') == 38 and outputs.get('reply_valid') == 1, 'interface')
    clk = ports['clk_net' if 'clk_net' in ports else 'clk']['bits']
    state, memories = {}, {}

    def add(key, direction, bits):
        require(key not in ports and bits, key)
        ports[key] = dict(direction=direction, bits=bits)

    for key, cell in list(module['cells'].items()):
        pins, params = cell['connections'], cell['parameters']
        if cell['type'] == '$dff':
            require(pins['CLK'] == clk and int(params['CLK_POLARITY'], 2) == 1, 'clock')
            reg, = [k for k, v in module['netnames'].items()
                    if v['bits'] == pins['Q'] and 'init' in v['attributes']]
            init = module['netnames'][reg]['attributes'].pop('init')
            require(init == '0' * len(pins['Q']) and reg not in state, reg)
            state[reg] = len(init)
            add('Q_' + reg, 'input', pins['Q'])
            add('D_' + reg, 'output', pins['D'])
        elif cell['type'] == '$mem_v2':
            # Same parameters (including INIT), tied controls and synchronous
            # writes. Prove equal addresses and writes for arbitrary common reads.
            memories[key] = params
            require(pins['RD_ARST'] == pins['RD_SRST'] == ['0'] and pins['RD_EN'] == ['1']
                    and params['RD_CLK_ENABLE'] == '0' and pins['WR_CLK'] in ([], clk), key)
            if pins['WR_CLK']:
                require(params['WR_CLK_ENABLE'] == params['WR_CLK_POLARITY'] == '1', key)
            for pin in ('RD_ADDR', 'RD_DATA', 'WR_EN', 'WR_ADDR', 'WR_DATA'):
                if pins[pin]:
                    add(key + '_' + pin, 'input' if pin == 'RD_DATA' else 'output', pins[pin])
        else:
            require(cell['type'].startswith('$') and
                    not any(x in cell['type'] for x in ('ff', 'mem', 'latch')), cell['type'])
            continue
        del module['cells'][key]
    (work / f'{name}.json').write_text(json.dumps({'modules': {name: module}}))
    return state, memories, outputs, {k: (v['direction'], len(v['bits'])) for k, v in ports.items()}


def relation(kind, side, mixed):
    common = 'Q_' if side == 'Q' else 'gold_D_'
    st, k, pos = (common + n for n in ('st', 'k', 'pos'))
    signed = common + 'signed_rw' if mixed else "1'b0"
    g, t = 'gold_' + side + '_', 'trial_' + side + '_'
    live = f'({st} == 2 || {st} == 3 || {st} == 7)'
    terms = [f'({st} != 7 || ({signed} && {k} == 48))',
             f'({st} != 3 || ({k}[1:0] == 0 && {k} <= ({signed} ? 64 : 44)))']
    for n in (('cmac_b', 'cmac_c') if mixed else ()):
        terms.append(f'(!({live} && {signed}) || {g}{n} == {t}{n})')
    if kind == 'shared':
        if mixed:
            terms.append(f'(!({live} && {signed}) || {g}cmac_a == {t}cmac_a)')
            # At most four bytes arrive per beat. Four accepted words
            # overwrite all of A before the first block can be consumed.
            for i in range(1, 5):
                terms.append(f'({st} != 1 || {pos} < {4*i} || '
                             f'{g}cmac_a[{32*i-1}:0] == {t}cmac_a[{32*i-1}:0])')
        image = f'{{{t}cmac_a,{t}cmac_b,{t}cmac_c[63:0]}}'
        shift = f'{{{g}ra,{g}rb,{g}rc}}'
        terms.append(f'({st} != 2 || {shift} == {image})')
        for offset in range(0, 41, 4):
            terms.append(f'({st} != 3 || {k} != {offset} || {shift} == ({image} << {8*offset}))')
        terms.append(f'({st} != 3 || {k} != 44 || {g}ra[127:96] == {t}cmac_c[31:0])')
    return ' &&\n'.join(terms)

def prove(a, b, work, kind):
    require(kind in ('writes', 'shared'), kind)
    work.mkdir()
    gold, gm, outputs, gp = step(a, work, 'gold')
    trial, tm, other, tp = step(b, work, 'trial')
    require(outputs == other and gm == tm, 'different outputs or memories')
    mixed = 'signed_rw' in gold
    different = {'cmac_b', 'cmac_c'} if mixed else set()
    if kind == 'shared':
        different |= {'ra', 'rb', 'rc', 'cmac_a', 'cmac_b', 'cmac_c'}
        require(gold.keys() - trial.keys() == {'ra', 'rb', 'rc'}, 'shift registers')
        require(trial.keys() - gold.keys() == (set() if mixed else {'cmac_a', 'cmac_b', 'cmac_c'}),
                'indexed registers')
    else:
        require(gold == trial, 'registers')
    separate = {p + n for n in different for p in ('Q_', 'D_')}
    require({k:v for k,v in gp.items() if k not in separate} ==
            {k:v for k,v in tp.items() if k not in separate}, 'common interface')
    inputs, wires, instances, equal = {}, [], [], []
    for label, ports in (('gold', gp), ('trial', tp)):
        connections = []
        for port, (direction, width) in ports.items():
            name = port if direction == 'input' and port not in separate else label + '_' + port
            connections.append(f'.{port}({name})')
            if direction == 'input':
                inputs[name] = f'input [{width-1}:0] {name}'
            else:
                wires.append(f'wire [{width-1}:0] {name};')
                if label == 'gold' and port not in separate:
                    eq = f'gold_{port} == trial_{port}'
                    if kind == 'shared' and port == 'reply_data':
                        # The TxHDL receiver accepts data only with valid.
                        # Also compare while waiting in OUT even if ready is low.
                        eq = f'((Q_st != 3 && !gold_reply_valid) || ({eq}))'
                    equal.append(eq)
        instances.append(f'{label} u_{label}(' + ', '.join(connections) + ');')
    equal.append(relation(kind, 'D', mixed))
    current = relation(kind, 'Q', mixed)
    lines = ['module check(' + ', '.join(inputs.values()) + ', output ok);', *wires, *instances,
             f'assign ok = !({current}) || (' + ' &&\n'.join(equal) + ');', 'endmodule']
    (work/'check.v').write_text('\n'.join(lines))
    script = ('read_json gold.json; read_json trial.json; read_verilog -noautowire check.v; '
              'hierarchy -check -top check; flatten; opt -full; check -assert; '
              'sat -verify -timeout 120 -prove ok 1 -show Q_st,Q_pos,Q_k,ok')
    with (work/'proof.log').open('w') as stream:
        subprocess.run(['yosys','-Q','-p',script], cwd=work, stdout=stream, stderr=subprocess.STDOUT,
                       check=True)
    print(f'PASS {kind} {a.name}: {sum(gold.values())} -> {sum(trial.values())} FF bits, '
          f'{len(gm)} paired memories, {sum(outputs.values())} output bits', flush=True)


if __name__ == '__main__':
    prove(*map(Path, sys.argv[1:4]), sys.argv[4])
