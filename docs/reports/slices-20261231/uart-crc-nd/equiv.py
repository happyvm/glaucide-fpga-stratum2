#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all register transitions and all outputs, including invalid cycles."""
from pathlib import Path
import sys
import subprocess

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'selection'))
from equivalence import transition, require

UNITS = {
    'fcs': ('eth_tx_fcs', dict(inp_ready=1, out_data=38, out_valid=1, body_len=16, finished=1)),
    'icmp6': ('icmp6', dict(meta_ready=1, payload_ready=1, resolve_ready=1, req_data=336,
                           req_valid=1, out_data=38, out_valid=1, learn_data=176, learn_valid=1))
}


def split(folder, name):
    marker = 'module arty_top_core_' + name + '('
    head, tail = (folder/'arty_top.v').read_text().split(marker)
    body, rest = tail.split('endmodule', 1)
    return (head, rest), '(' + body + 'endmodule\n'


def prove(ref, work, kind, profile):
    name, outputs = UNITS[kind]
    before, after = ref/'verify'/profile, work/profile
    if profile == 'sfd':
        before, after = ref/'synth/rtl', work/'synth/rtl'
    context, a = split(before, name)
    other, b = split(after, name)
    require(a != b and context == other, f'{profile}: changed context or no change')
    for aux in ('arty_top_board.v', 'arty_reset.v', 'files.f'):
        if (before/aux).exists() or (after/aux).exists():
            require((before/aux).read_bytes() == (after/aux).read_bytes(), aux)
    run = work/'proof'/profile
    run.mkdir(parents=True, exist_ok=True)
    results = []
    for label, src in [('gold', a), ('trial', b)]:
        src = 'module ' + label + src.replace('clk_net', 'clk')
        results.append(transition(run, label, src, expected_outputs=outputs))
    require(results[0] == results[1], 'state or interface')
    state, ports = results[0]
    width = state['st']
    # Constant propagation before the SAT pass avoids a large XOR cone.
    script = ('read_json gold_step.json; read_json trial_step.json; '
              'miter -equiv -flatten gold trial check; hierarchy -top check; '
              'opt_clean; check -assert; design -save pair; ')
    for st in range(1 << width):
        script += (f'design -load pair; cd check; delete -input in_Q_st; connect -set in_Q_st {width}\'d{st}; '
                   'opt -full; check -assert; sat -verify -timeout 60 -prove trigger 0; ')
    (run/'compare.ys').write_text(script)
    with (run/'proof.log').open('w') as stream:
        subprocess.run(['yosys','-Q','compare.ys'], cwd=run, check=True,
                       stdout=stream, stderr=subprocess.STDOUT)
    require((run/'proof.log').read_text().count('no model found: SUCCESS') == 1 << width, 'proof count')
    print(f'PASS {kind} {profile} states={1 << width} bits={sum(state.values())} outputs={sum(outputs.values())}', flush=True)


if __name__ == '__main__':
    for profile in sys.argv[4:] or ['rtl','plain','server','native','full','sfd']:
        prove(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],profile)
