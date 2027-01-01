#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that each original TX producer is out of the request state while its slot is full."""
from pathlib import Path
import re
import sys
import subprocess
from prepare import PAIRS

GROUPS = {
    'sources': ('server client', 'rm cq4 cq6'),
    'ntp': ('route uarb4 uarb6 udp4_tx udp6_tx', 'rm q4 q6 cq4 cq6 uq4 uq6'),
    'udp': ('udp4_tx udp6_tx arb4 arb6', 'ut4r ut6r'),
    'eth': ('arp ipv4_tx ipv6_tx tx_arb', 'h0 h1 h2'),
}
STATES = dict(server='is_meta', client='is_req', route='is_idle', uarb4='is_idle', uarb6='is_idle',
              udp4_tx='is_req', udp6_tx='is_req', arp='t_idle', ipv4_tx='is_idle', ipv6_tx='is_idle')


def block(text, pattern):
    result, = re.findall(pattern, text, re.M | re.S)
    return result


def build(path, group, folder):
    text = path.read_text()
    core = block(text, r'^module arty_top_core\(.*?^endmodule')
    units, queue_names = GROUPS[group]
    names = queue_names.split()
    payloads = [PAIRS[q] for q in names]
    inputs = ['input clk_net, input rst_net, input rst']
    channels = [block(text, r'^module arty_top_txhdl_chan #.*?^endmodule')]
    logic = []
    port_map = {}
    mapped = set()
    for name in names + payloads:
        # Keep the generated handshake, reset, and all payload bits. Allow
        # arbitrary metadata at consumers, even when held (overapproximation).
        inst = block(core, rf'^  arty_top_txhdl_chan #[^\n]* {name}_chan\(.*?^  \);')
        if '.clk(clk_net), .rst(rst_net)' not in inst:
            raise ValueError(name)
        for side in ['tx', 'rx']:
            for suffix in ['ready', 'valid'] + (['data'] if name in payloads else []):
                wire = f'{name}_{side}_{suffix}'
                if f'.{side}_{suffix}({wire})' not in inst:
                    raise ValueError(wire)
                port_map[wire] = '[37:0]' if suffix == 'data' else ''
                if group == 'sources' and side == 'rx':
                    del port_map[wire]
                elif group == 'sources' and suffix == 'ready':
                    inputs.append(f'input {wire}')
                else:
                    logic.append(f'wire {port_map[wire]} {wire};')
        if name in names:
            inst = re.sub(r'\.W\(\d+\)', '.W(1)', inst)
            inst = re.sub(r'\.tx_data\(\w+\)', ".tx_data(1'b0)", inst)
            inst = re.sub(r'\.rx_data\(\w+\)', '.rx_data()', inst)
        if group != 'sources':
            logic.append(inst)
    observed = {}
    for unit in units.split():
        module = 'arty_top_core_' + unit
        src = block(text, rf'^module {module}\(.*?^endmodule')
        instance = block(core, rf'^  {module} {unit}\(.*?^  \);')
        links = dict(re.findall(r'\.(\w+)\((\w+)\)', instance))
        header = src.split('(', 1)[1].split(');', 1)[0]
        conns = []
        monitors = []
        for port in header.split(','):
            direction, width, pin = re.fullmatch(r'\s*(input|output)\s+(\[\d+:0\])?\s*(\w+)\s*', port).groups()
            wire = links.get(pin)
            if wire in port_map:
                if (width or '') != port_map[wire] or wire in mapped:
                    raise ValueError(wire)
                mapped.add(wire)
                for name in names:
                    if wire == name+'_tx_valid':
                        observed[name] = unit
                        monitors.append(name)
            elif pin in ['clk_net', 'rst_net', 'rst']:
                if wire != pin:
                    raise ValueError(pin)
            elif unit == 'client' and re.fullmatch(r'up[0-3]_v6', pin):
                if wire != pin or f'assign {pin} = 0;' not in text:
                    raise ValueError(pin)
                # Constant for each upstream, arbitrary across executions.
                wire = unit+'__'+pin
                logic.append(f'(* anyconst *) reg {wire};')
            elif direction == 'input':
                wire = unit+'__'+pin
                inputs.append(f'input {width or ""} {wire}')
            else:
                continue
            conns.append(f'.{pin}({wire})')
        if monitors:
            src = src.replace('(\n', '(\n  output offer_phase,\n', 1)
            src = src.replace('endmodule', f'  assign offer_phase = {STATES[unit]};\nendmodule')
            logic.append(f'wire {unit}_phase;')
            conns.append(f'.offer_phase({unit}_phase)')
        channels.append(src)
        logic.append(f'{module} {unit}(' + ','.join(conns) + ');')
    if group in ('sources', 'ntp'):
        for name in ('rm', 'cq4', 'cq6'):
            data = PAIRS[name]
            producer = 'server' if name == 'rm' else 'client'
            if group == 'ntp':
                # Independent abstract senders, governed only by the proved contract.
                producer = name+'_sender'
                observed[name] = producer
                inputs.append(f'input {producer}_phase')
                for wire in (name+'_tx_valid', data+'_tx_valid', data+'_tx_data'):
                    logic.append(f'assign {wire} = {wire}_free;')
                    inputs.append(f'input {port_map[wire]} {wire}_free')
                    mapped.add(wire)
                mapped.update([name+'_tx_ready',data+'_tx_ready'])
            check = 'assert' if group == 'sources' else 'assume'
            logic.append(f'''reg [1:0] stage_{name}=0;
always @(posedge clk_net) begin
    if (rst_net) stage_{name} <= 0;
    else begin
        {check}(!{name}_tx_valid || ({name}_tx_ready && {producer}_phase && stage_{name}==0));
        {check}(!{producer}_phase || stage_{name}==0);
        {check}(!{data}_tx_valid || ({data}_tx_ready && stage_{name}!=0));
        {check}(!{data}_tx_valid || !{data}_tx_data[1] || stage_{name}==3);
        if ({name}_tx_valid) stage_{name} <= 1;
        if ({data}_tx_valid) stage_{name} <= {data}_tx_data[1] ? 0 :
            (stage_{name}==3 ? 3 : stage_{name}+1);
    end
end''')
    if mapped != set(port_map) or set(observed) != set(names):
        raise ValueError(set(port_map) - mapped)
    for name, producer in observed.items():
        if group == 'sources':
            continue
        logic.append(f"""always @(posedge clk_net) if (!rst_net) begin
            assert(!{name}_rx_valid || !{producer}_phase);
            assert(!{name}_rx_valid || !{name}_tx_valid);
            assert({name}_tx_ready);
        end""")
    folder.mkdir()
    (folder/'dut.v').write_text('\n'.join(channels))
    (folder/'test.sv').write_text('module test('+',\n'.join(inputs)+');\n'+'\n'.join(logic)+'\nendmodule\n')


def prove(folder):
    (folder/'proof.sby').write_text("""[options]
mode prove
[engines]
abc pdr
[script]
read_verilog dut.v
read_verilog -formal -sv test.sv
prep -top test -flatten
cutpoint test/t:$mem_v2
opt_clean -purge
[files]
dut.v
test.sv
""")
    with (folder/'result.log').open('w') as stream:
        subprocess.run(['sby','proof.sby'], stdout=stream, stderr=subprocess.STDOUT,
                       cwd=folder, check=True, timeout=360)
    if 'DONE (PASS, rc=0)' not in (folder/'result.log').read_text():
        raise ValueError(folder)
    print('PASS', folder.name)


if __name__ == '__main__':
    source, group, dest = sys.argv[1:]
    build(Path(source), group, Path(dest))
    prove(Path(dest))
