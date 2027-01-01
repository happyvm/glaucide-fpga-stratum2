#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Sequential refinement of the actual narrow Arty metadata channels."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]/'tools/formal'))
from arty_metadata import dad_sources, domains, packets
from store import once


def channels(text):
    blocks = re.findall(r'  // (\w+): (\d+) -> (\d+) bits per slot\n(.*?)\x60ifdef CHECK_METADATA', text, re.S)
    values = dict(packets())
    if sorted(x[0] for x in blocks) != sorted(values):
        raise ValueError('unexpected Arty channels')
    full, compressed, code = re.findall(
        r'  // IPv6 prefix: (\d+) -> (\d+) bits, preserving the destination class\.\n(.*?)\x60ifdef CHECK_METADATA',
        text, re.S)[0]
    blocks.append(('h', full, compressed, code))
    values['h'] = 'x[417:0]'
    for name, full, compressed, code in blocks:
        (kind, instance), = re.findall(
            r'^  (arty_top_txhdl_chan(?:_chain)?|metadata_distributed|metadata_block|metadata_banks) '
            r'(#\(\.W\('+compressed+r'\)\) '+name+r'_chan\(.*?^  \);)',
            text, re.S | re.M)
        if kind.startswith('metadata_') and name not in ('u6m', 'open6m', 'n6m', 's6m'):
            raise ValueError(f'unexpected memory trial on {name}')
        fifo, = re.findall('^module '+kind+r' #.*?^endmodule$', text, re.S | re.M)
        yield name, int(full), int(compressed), code, values[name], fifo, kind, instance


def miter(rtl, item):
    name, full, width, codec, value, fifo, kind, instance = item
    chain = kind.endswith('_chain')
    limit = 4 if chain else 2
    checks = [
        'a <= 2', 'b <= 2', f'{name}_tx_ready == (a < 2)',
        f'{name}_rx_valid == ({("b" if chain else "a")} != 0)',
        f'{name}_rx_data == ({name}_rx_valid ? word0 : 0)',
    ]
    if chain:
        expose = 'output [1:0] seen_a, seen_b, seen_wr, seen_rd, output [W-1:0] s0, s1, s2, s3'
        signals = 'wire [1:0] seen_a, seen_b, seen_wr, seen_rd; wire [N-1:0] s0, s1, s2, s3;'
        assign = '''assign seen_a = first;
assign seen_b = second;
assign seen_rd = rd;
assign seen_wr = wr;
''' + '\n'.join(f"assign s{i} = storage[rd+2'd{i}];" for i in range(4))
        ports = ['seen_a', 'seen_b', 'seen_wr', 'seen_rd', 's0', 's1', 's2', 's3']
        checks += ['seen_a == a', 'seen_b == b', 'seen_wr == ((seen_rd + used) & 3)']
        for i in range(4):
            checks.append(f"used <= {i} || {name}_unpack(s{i}, 1'b1) == word{i}")
    else:
        expose = 'output [W-1:0] s1'
        signals = 'wire [N-1:0] s1;'
        assign = 'assign s1 = tail;'
        ports = ['s1']
        if kind == 'metadata_banks':
            assign = 'assign s1 = front ? bank0 : bank1;'
        elif kind.startswith('metadata_'):
            expose += ', output zero_rows'
            signals += ' wire zero_rows;'
            assign = """assign s1 = mem[{1'b0,~front}];
assign zero_rows = mem[2] == 0 && mem[3] == 0;"""
            ports.append('zero_rows')
            checks.append('zero_rows')
        checks += ['b == 0', f"a != 2 || {name}_unpack(s1, 1'b1) == word1"]
    fifo = once(fifo, 'input rx_ready', 'input rx_ready, '+expose)
    fifo = once(fifo, 'endmodule', assign+'\nendmodule')
    extra = ', '.join(f'.{port}({port})' for port in ports)
    instance = once(instance, '  );', '    , '+extra+'\n  );')
    sample = f'{name}_tx_data'
    if name == 'h':
        more = " || x[161:34] == all_nodes" if width == 293 else ""
        sample = '''{x[417:162], (x[161:34] == local_ll || x[161:34] == local_gua ||
                   x[161:34] == solicited_node@MORE@) ? x[161:34] : 128'd0, x[33:0]}'''.replace('@MORE@', more)
    words = '\n'.join(f'reg [F-1:0] word{i} = 0;' for i in range(limit))
    moves = '\n'.join(f'if (pop) word{i} <= word{i+1};' for i in range(limit-1))
    writes = '\n'.join(f'if (push && at == {i}) word{i} <= sample;' for i in range(limit))
    advance = '''a <= a + push - transfer;
        b <= b + transfer - pop;''' if chain else 'a <= a + push - pop;'
    decision = ' &&\n    '.join('('+expr+')' for expr in checks)
    return fifo + f"""
module miter(input clk_net, rst_net, offer, consume, input [544:0] x,
             input use_ll, multicast, family, signed_pkt, nd, udp, output ok);
localparam F = {full}, N = {width};
{chr(10).join(domains(rtl))}
reg [1:0] a = 0, b = 0;
wire [2:0] used = 3'd0 + a + b;
wire push = offer && a < 2;
wire pop = consume && {('b' if chain else 'a')} != 0;
wire transfer = a != 0 && b < 2;
wire [2:0] at = used - pop;
wire [F-1:0] {name}_tx_data = {{{value}}};
wire [F-1:0] sample = {sample};
wire [F-1:0] {name}_rx_data;
wire {name}_tx_ready, {name}_rx_valid;
wire {name}_tx_valid = push, {name}_rx_ready = consume;
{signals}
{codec}
{kind} {instance}
{words}
always @(posedge clk_net) begin
    if (rst_net) begin
        a <= 0;
        b <= 0;
    end else begin
        {advance}
        {moves}
        {writes}
    end
end
assign ok = {decision};
endmodule
"""


def prove(work, model, faulty=False):
    work.mkdir(parents=True)
    (work/'test.sv').write_text(model)
    prefix = """read_verilog -sv -noautowire test.sv
hierarchy -top miter
proc
flatten
"""
    script = prefix + """opt_clean
memory_map
opt -full
check -assert
sat -timeout 90 -seq 1 -prove ok 1
setattr -unset init w:*
sat -timeout 90 -seq 2 -set-at 1 ok 1 -prove-skip 1 -prove ok 1
"""
    with (work/'log').open('w') as stream:
        r = subprocess.run(['yosys', '-p', script], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    log = (work/'log').read_text()
    answers = re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log)
    if r.returncode or answers != ['SUCCESS', 'FAIL' if faulty else 'SUCCESS']:
        raise ValueError((work.name, answers, log[-300:]))
    return work.name


def main(top, work):
    text = top.read_text()
    items = list(channels(text))
    if len(items) != 33 or sum(it[6].endswith('_chain') for it in items) != 3:
        raise ValueError('unexpected codec set')

    def check(item):
        model = miter(text, item)
        return prove(work/item[0], model)
    with ThreadPoolExecutor(4) as pool:
        for name in pool.map(check, items):
            print(name, 'PASS', flush=True)
    by_name = {item[0]: item for item in items}
    last = 3 if by_name["h"][2] == 292 else 4
    bits = 2 if last == 3 else 3
    for name, label, old, new in [
        ('ut4r', 'length', 'ut4r_tx_data[2]', 'ut4r_tx_data[1]'),
        ('a6r', 'hop', 'a6r_tx_data[0]', 'a6r_tx_data[6]'),
        ('rm', 'overwrite', 'if (!tail_v)', 'if (tail_v)'),
        ('h', 'class', f"{bits}'d{last} : {bits}'d0;", f"{bits}'d{last-1} : {bits}'d0;"),
        ('i4m', 'address', 'storage[wr] <=', "storage[wr+2'd1] <="),
        ('u4m', 'transfer', 'second != 2;', 'second != 1;'),
        ('i6m', 'head', 'rd + pop;', 'rd;'),
    ]:
        model = once(miter(text, by_name[name]), old, new)
        prove(work/label, model, faulty=True)
        print(name, label, 'rejected', flush=True)
    if dad_sources(text):
        # Corrupt only the valid :: alternative, keeping both configured
        # unicast addresses and the idle output intact.
        for name in ('ie6r', 'ic6r', 'a6r'):
            model = once(miter(text, by_name[name]),
                         ": 128'b0) : 128'b0", ": 128'd1) : 128'b0")
            prove(work/(name + '_dad'), model, faulty=True)
            print(name, 'dad rejected', flush=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
