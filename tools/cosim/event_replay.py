#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay a VCD with the recorded clock transitions, including arbitrary phases."""
from itertools import chain
from pathlib import Path
import sys
from stream_replay import ports, read_vcd


def generate(bench):
    spec = ports(bench / 'dut.ports')
    by_name = {p[0]: p for p in spec}
    clocks = [p for p in spec if p[1] == 'clock']
    inputs = [p for p in spec if p[1] in ('in', 'rxin', 'txin')]
    outputs = [p for p in spec if p[1] in ('out', 'rxout', 'txout', 'wire')]
    regs = [p for p in spec if p[1] in ('reg', 'regf')]
    if not clocks:
        raise ValueError('no clock')
    unmarked = 'clk' if 'clk' in {p[0] for p in clocks} else clocks[0][0]
    trace = read_vcd(bench / 'trace.vcd')
    signals, first = next(trace)
    for name, direction, width, alias, _ in spec:
        if alias not in signals or signals[alias][1] != width:
            raise ValueError(f'missing or wrong width for {name}: {alias}')
    def read(snapshot, p):
        return snapshot[1][signals[p[3]][0]]
    prefix = [first]
    for _ in range(1023):
        try:
            _, snap = next(trace)
        except StopIteration:
            break
        prefix.append(snap)
    # The first snapshot may be inside the high half of an already running
    # clock. Infer its level one tick earlier so no false initial edge occurs.
    initial = {}
    for p in clocks:
        levels = [read(s, p) for s in prefix]
        if levels[0] == '0':
            initial[p[0]] = '0'
            continue
        rising = [i for i in range(1,len(levels)) if levels[i]=='1' and levels[i-1]=='0']
        falling = [i for i in range(1,len(levels)) if levels[i]=='0' and levels[i-1]=='1']
        if len(rising) >= 2 and falling:
            period = rising[1] - rising[0]
            # Recorded high_at uses floor(period/2), including odd periods.
            initial[p[0]] = '0' if falling[0] == period//2 else '1'
        elif len(falling) >= 2:
            period = falling[1] - falling[0]
            initial[p[0]] = '0' if falling[0] == period//2 else '1'
        else:
            raise ValueError(f'not enough transitions on {p[0]} to recover its initial phase')
    fw = 1 + len(clocks) + sum(p[2] for p in inputs) + sum(p[2]+1 for p in outputs) + sum(p[2] for p in regs)
    previous, count = None, 0
    before = initial.copy()
    with (bench / 'vectors.hex').open('w') as stream:
        for snapshot in chain(prefix, (snap for _, snap in trace)):
            levels = {p[0]: read(snapshot,p) for p in clocks}
            rising = {n for n in levels if levels[n]=='1' and before[n]=='0'}
            fields = ['1', *[levels[p[0]] for p in clocks]]
            for p in inputs:
                if p[1] in ('rxin','txin'):
                    if previous is None:
                        bits = '1'.zfill(p[2]) if p[1]=='txin' and p[0].endswith('_ready') else '0'*p[2]
                    else:
                        bits = read(previous,p)
                else:
                    bits = read(snapshot,p)
                fields.append(bits)
            for p in outputs:
                name, direction, width, _, associated = p
                enabled = (associated if associated in levels else unmarked) in rising
                if direction == 'txout' and name.endswith('_data'):
                    enabled = enabled and read(snapshot,by_name[name.removesuffix('_data')+'_valid'])=='1'
                fields.append(read(snapshot,p) + ('1' if enabled else '0'))
            for p in regs:
                fields.append(read(snapshot,p))
            bits = ''.join(fields)
            if len(bits) != fw:
                raise ValueError('invalid frame width')
            stream.write(f'{int(bits,2):x}\n')
            previous = snapshot
            before = levels
            count += 1
    if count == 0:
        raise ValueError('empty trace')
    (bench / 'replay.meta').write_text(f'{count} {int("".join(initial[p[0]] for p in clocks),2):x}\n')
    declarations, maps = [], []
    for name, direction, width, _, _ in spec:
        if direction in ('reg','regf','wire'):
            continue
        size = '' if width == 1 else f'[{width-1}:0] '
        if direction in ('in','rxin','txin','clock'):
            init = 1 if direction=='txin' and name.endswith('_ready') else 0
            # Declaration initialization must match the initial clock level.
            if direction == 'clock':
                init = int(initial[name])
            declarations.append(f'reg {size}{name} = {init};')
        else:
            declarations.append(f'wire {size}{name};')
        maps.append(f'.{name}({name})')
    body = ['`timescale 1ns/1ps','module dut_tb;',*declarations,
            f'dut uut({", ".join(maps)});','integer errors=0;', f'reg [{fw-1}:0] frame;',
            f'reg [{len(clocks)-1}:0] initial_clocks;', 'integer fd, metadata, n, i, count;', 'initial begin',
            'metadata=$fopen("replay.meta","r");', 'if (!metadata) $fatal(1,"no replay metadata");',
            'n=$fscanf(metadata,"%d %h",count,initial_clocks);', 'if (n!=2 || count<=0) $fatal(1,"invalid replay metadata");', '$fclose(metadata);',
            'if ({'+', '.join(p[0] for p in clocks)+'} !== initial_clocks) $fatal(1,"initial clock phase mismatch");',
            'fd=$fopen("vectors.hex","r");','if (!fd) $fatal(1,"no vectors");', 'for (i=0;i<count;i=i+1) begin',
            'n=$fscanf(fd,"%h",frame);', f"if (n!=1 || frame[{fw-1}] !== 1'b1) $fatal(1,\"missing vector %0d\",i);"]
    offset = fw-2
    def field(width):
        nonlocal offset
        high=offset; offset-=width
        return f'frame[{high}]' if width==1 else f'frame[{high}:{offset+1}]'
    clock_fields = [(p[0],field(1)) for p in clocks]
    for p in inputs:
        body.append(f'{p[0]} = {field(p[2])};')
    body.append('#0.1;')
    for name,direction,width,_,_ in outputs:
        expected,check=field(width),field(1)
        signal=f'uut.{name}' if direction=='wire' else name
        body.extend([f'if ({check} && {signal} !== {expected}) begin',
                     f'$display("{name} differs at tick %0d: expected %0h, got %0h", i, {expected}, {signal});', 'errors=errors+1;', 'end'])
    for name,value in clock_fields:
        body.append(f'{name} = {value};')
    body.append('#0.1;')
    for name,direction,width,_,_ in regs:
        expected=field(width)
        body.extend([f'if (uut.{name} !== {expected}) begin',
                     f'$display("{name} differs at tick %0d: expected %0h, got %0h", i, {expected}, uut.{name});','errors=errors+1;','end'])
    assert offset == -1
    body.extend(['#0.8;','end','n=$fscanf(fd,"%h",frame);','if (n==1 || !$feof(fd)) $fatal(1,"unexpected vector");', '$fclose(fd);',
                 'if (errors == 0) $display("the lowering agrees with the trace");', 'else $fatal(1,"the lowering differs from the trace");','$finish;','end','endmodule'])
    (bench/'tb.v').write_text('\n'.join(body)+'\n')
    return count


if __name__ == '__main__':
    print(f'{generate(Path(sys.argv[1]))} event vectors')
