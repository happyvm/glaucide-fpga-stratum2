# SPDX-License-Identifier: Apache-2.0
'''Inventory named storage and fanout in the pre-pack Yosys JSON.
Usage: python3 audit_storage.py retained.json
Counts of FF use unique net IDs, even if several aliases name one output.
'''
import collections
import hashlib
import json
from pathlib import Path
import re
import sys

raw = Path(sys.argv[1]).read_bytes()
top = json.loads(raw)['modules']['arty_top']
nets = top['netnames']
fanout = collections.Counter()
ff = {}
memory = collections.Counter()
dsp = collections.Counter()
for name, cell in top['cells'].items():
    kind = cell['type']
    pins = cell['connections']
    if kind.startswith('FD'):
        ff[pins['Q'][0]] = pins['C'][0]
    if kind.startswith('RAM'):
        memory[(kind, re.sub(r'\.\d+\.\d+$', '', name))] += 1
    if kind.startswith('DSP'):
        dsp[name.split('$split32.v')[0]] += 1
    for port, bits in pins.items():
        if cell['port_directions'].get(port) == 'input':
            fanout.update(b for b in bits if isinstance(b, int))

channels = collections.defaultdict(set)
wide = set()
named = collections.defaultdict(list)
for name, net in nets.items():
    if name.startswith('$'):
        continue
    bits = net['bits']
    m = re.fullmatch(r'(.+_chan)\.(head|h1|head_v|tail_v)', name)
    for i, bit in enumerate(bits):
        if not isinstance(bit, int):
            continue
        named[bit].append(name + (f'[{i}]' if len(bits) > 1 else ''))
        if m and bit in ff:
            channels[m[1]].add(bit)
            if len(bits) >= 200:
                wide.add(bit)

clock_names = ['core.clk', 'core.a4p_chan.clk', 'core.clk_sync', 'core.clk_rx', 'core.clk_tx']
clocks = {nets[n]['bits'][0]: n for n in clock_names}
stored = set().union(*channels.values())
high = sorted(((fanout[b], min(names, key=len)) for b, names in named.items()
               if b in ff), reverse=True)
report = {
    'json_sha256': hashlib.sha256(raw).hexdigest(),
    'ff': len(ff),
    'ff_by_clock': dict(collections.Counter(clocks.get(c, '?') for c in ff.values())),
    'named_channel_ff': len(stored),
    'internal_channel_ff': len(set().union(*(bits for n, bits in channels.items() if '.' in n))),
    'wide_named_channel_ff': len(wide),
    'wide_by_clock': dict(collections.Counter(clocks.get(ff[b], '?') for b in wide)),
    'channels': dict(sorted(((k, len(v)) for k, v in channels.items()), key=lambda x: (-x[1], x[0]))),
    'ram_cells': {k + ' ' + n: v for (k, n), v in sorted(memory.items())},
    'dsp_cells': dict(dsp),
    'top_named_ff_fanout_by_input_pin': high[:20],
    'selected_fanout_by_input_pin': {
        (n + f'[{i}]'): fanout[nets[n]['bits'][i]] for n, i in
        [('core.clock.inc', 39), ('core.clock.step_en', 0), ('core.v4p_chan.head_v', 0)]
    }
}
print(json.dumps(report, indent=2))
