#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bounded-memory VCD replay for long Glaucide traces.

Uses the same edge conventions as the pinned TxHDL fst2tb. The trace
is consumed with bounded lookahead and the simulator reads frames lazily.
"""
from pathlib import Path
import sys


def read_vcd(path):
    with path.open() as stream:
        scopes, signals = [], {}
        for line in stream:
            f = line.split()
            if not f:
                continue
            if f[0] == '$scope':
                scopes.append(f[2])
            elif f[0] == '$upscope':
                scopes.pop()
            elif f[0] == '$var':
                name = '.'.join([*scopes, f[4]])
                if name in signals:
                    raise ValueError(f'duplicate signal {name}')
                signals[name] = (f[3], int(f[2]))
            elif f[0] == '$enddefinitions':
                break
        by_id = {ident: width for ident, width in signals.values()}
        values, at = {}, None
        def snapshot(tick):
            if len(values) != len(by_id):
                missing = set(by_id) - values.keys()
                raise ValueError(f'missing values at tick {tick}: {missing}')
            return tick, values.copy()
        for line in stream:
            line = line.strip()
            if not line or line.startswith('$'):
                continue
            if line.startswith('#'):
                tick = int(line[1:])
                if at is not None:
                    if tick != at + 1:
                        raise ValueError(f'noncontiguous VCD tick {at} -> {tick}')
                    yield signals, snapshot(at)
                elif tick != 0:
                    raise ValueError('VCD must start at zero')
                at = tick
            else:
                if line.startswith('b'):
                    value, ident = line[1:].split()
                else:
                    value, ident = line[0], line[1:]
                if ident not in by_id or any(bit not in '01' for bit in value):
                    raise ValueError(f'unsupported VCD signal value: {line}')
                values[ident] = value.zfill(by_id[ident])
        if at is not None:
            yield signals, snapshot(at)


def ports(path):
    result = []
    for line in path.read_text().splitlines():
        f = line.split()
        if len(f) < 3 or f[1] == 'mem':
            continue
        name, direction, width, *rest = f
        clock = next((v[1:] for v in rest if v.startswith('@')), 'clk')
        if direction == 'inout':
            raise ValueError('streaming replay does not drive pads')
        alias = next((v for v in rest if not v.startswith('@')), None)
        if direction == 'clock':
            trace = f'clocks.{name}'
        elif direction in ('reg', 'regf', 'wire'):
            trace = f'dut.{name}'
        elif direction.startswith(('rx', 'tx')):
            channel, field = name.rsplit('_', 1)
            trace = f'{alias or channel}.{direction[:2]}_{field}'
        else:
            trace = alias or name
        result.append((name, direction, int(width), trace, clock))
    return result


def generate(bench):
    spec = ports(bench / 'dut.ports')
    by_name = {p[0]: p for p in spec}
    input_ports = [p for p in spec if p[1] in ('in', 'rxin', 'txin')]
    check_ports = [p for p in spec if p[1] in ('reg', 'regf')] + [p for p in spec if p[1] in ('out', 'rxout', 'txout', 'wire')]
    trace = read_vcd(bench / 'trace.vcd')
    signals, first = next(trace)
    for name, direction, width, alias, _ in spec:
        if alias not in signals or signals[alias][1] != width:
            raise ValueError(f'missing or wrong width for {name}: {alias}')
    def read(snapshot, p):
        return snapshot[1][signals[p[3]][0]]
    clock_ports = [p for p in spec if p[1] == 'clock']
    prefix = [first]
    for _ in range(255):
        try:
            _, snap = next(trace)
        except StopIteration:
            break
        prefix.append(snap)
    shapes = {}
    for p in clock_ports:
        levels = [read(s, p) for s in prefix]
        edges = [i for i in range(1, len(levels)) if levels[i] == '1' and levels[i-1] == '0']
        if len(edges) < 2:
            raise ValueError(f'not enough rising edges on {p[0]} for streaming replay')
        first_edge = 0 if levels[0] == '1' else edges[0]
        period = edges[1] - edges[0]
        shapes[p[0]] = first_edge, period
    unmarked = 'clk' if 'clk' in shapes else clock_ports[0][0]
    def shape(p):
        return shapes[p[4]] if p[4] in shapes else shapes[unmarked]
    def edge(p, t):
        first_edge, period = shape(p)
        return t >= first_edge and (t - first_edge) % period == 0
    def next_edge(p, t):
        first_edge, period = shape(p)
        return first_edge if t <= first_edge else first_edge + ((t-first_edge + period-1)//period)*period
    def validate(snapshot):
        for p in clock_ports:
            first_edge, period = shapes[p[0]]
            at = snapshot[0]
            expected = '1' if at >= first_edge and (at-first_edge)%period < period//2 else '0'
            if read(snapshot, p) != expected:
                raise ValueError(f'irregular clock {p[0]} at tick {at}')
    fw = 1 + sum(p[2] for p in input_ports) + sum(p[2] + 1 for p in check_ports)
    last_inputs = {p[0]: ('1'.zfill(p[2]) if p[1] == 'txin' and p[0].endswith('_ready') else '0'*p[2]) for p in input_ports}
    pending = {}
    count, t, last = 0, 0, 0
    lookahead = max(period for _, period in shapes.values()) + 2
    def frame(stream, tick):
        values = ['1']
        for p in input_ports:
            when = tick if p[1] in ('rxin', 'txin') else next_edge(p, tick+2)
            if when in pending:
                last_inputs[p[0]] = read(pending[when], p)
            values.append(last_inputs[p[0]])
        for p in check_ports:
            name, direction, width, _, _ = p
            when = tick if direction == 'reg' else tick-1 if direction == 'regf' else tick+shape(p)[1]
            snapshot = pending.get(when)
            if direction in ('rxout','txout') and not name.endswith('_data') and not edge(p,when):
                snapshot = None
            if direction == 'txout' and name.endswith('_data') and (not edge(p,when) or snapshot is None or read(snapshot, by_name[name.removesuffix('_data')+'_valid']) != '1'):
                snapshot = None
            values.append('0'*width+'0' if snapshot is None else read(snapshot,p)+'1')
        bits = ''.join(values)
        if len(bits) != fw:
            raise ValueError('incorrect frame width')
        stream.write(f'{int(bits,2):x}\n')
    import itertools
    with (bench / 'vectors.hex').open('w') as stream:
        for snap in itertools.chain(prefix, (snap for _, snap in trace)):
            validate(snap)
            last = snap[0]
            pending[last] = snap
            while t + lookahead <= last:
                frame(stream,t); count += 1; t += 2
                pending.pop(t-3,None); pending.pop(t-2,None)
        while t+2 <= last:
            frame(stream,t); count += 1; t += 2
            pending.pop(t-3,None); pending.pop(t-2,None)
    if count == 0:
        raise ValueError('no complete simulation cycle')
    declarations, maps = [], []
    for name, direction, width, _, _ in spec:
        if direction in ('reg', 'regf', 'wire'):
            continue
        size = '' if width == 1 else f'[{width-1}:0] '
        if direction in ('in', 'rxin', 'txin', 'clock'):
            init = 1 if direction == 'txin' and name.endswith('_ready') else 0
            declarations.append(f'reg {size}{name} = {init};')
        else:
            declarations.append(f'wire {size}{name};')
        maps.append(f'.{name}({name})')
    # Keep the generated testbench independent of the test length and
    # initial inputs. The same compiled design can then replay every trace
    # with the same specialization and clock shape.
    initial = [p for p in input_ports if p[1] == 'in']
    iw = max(1, sum(p[2] for p in initial))
    init_bits = ''.join(read(first, p) for p in initial) or '0'
    (bench / 'replay.meta').write_text(f'{count} {int(init_bits, 2):x}\n')
    body = ['`timescale 1ns/1ps', 'module dut_tb;', *declarations,
            f'dut uut({", ".join(maps)});', 'integer errors=0;']
    for clock_name, (phase, period) in shapes.items():
        body.extend([f'initial begin {clock_name}=0; #{phase+0.5};',
                     f'forever begin {clock_name}=1; #{period/2}; {clock_name}=0; #{period/2}; end', 'end'])
    body.extend([f'reg [{fw-1}:0] frame;', f'reg [{iw-1}:0] initial_frame;',
                 'integer fd, metadata, n, i, count;', 'initial begin',
                 'metadata=$fopen("replay.meta","r");', 'if (!metadata) $fatal(1,"no replay metadata");',
                 'n=$fscanf(metadata,"%d %h",count,initial_frame);',
                 'if (n!=2 || count<=0) $fatal(1,"invalid replay metadata");', '$fclose(metadata);'])
    if initial:
        body.append('{' + ', '.join(p[0] for p in initial) + '}=initial_frame;')
    body.extend(['fd=$fopen("vectors.hex","r");', 'if (!fd) $fatal(1,"no vectors");',
                 'for (i=0;i<count;i=i+1) begin', '#1;', 'n=$fscanf(fd,"%h",frame);',
                 f"if (n!=1 || frame[{fw-1}] !== 1'b1) $fatal(1,\"missing vector %0d\",i);"])
    offset = fw - 2
    def field(width):
        nonlocal offset
        high = offset; offset -= width
        return f'frame[{high}]' if width == 1 else f'frame[{high}:{offset+1}]'
    for p in input_ports:
        body.append(f'{p[0]} = {field(p[2])};')
    body.append('#0.1;')
    for name, direction, width, _, _ in check_ports:
        expected, check = field(width), field(1)
        signal = f'uut.{name}' if direction in ('reg','regf','wire') else name
        # Keep the comparison syntax compatible with qualify_ready.py.
        body.extend([f'if ({check} && {signal} !== {expected}) begin',
                     f'$display("{name} differs at tick %0d: expected %0h, got %0h", $time, {expected}, {signal});',
                     'errors = errors + 1;', 'end'])
    assert offset == -1
    body.extend(['#0.9;', 'end', 'n=$fscanf(fd,"%h",frame);', 'if (n==1 || !$feof(fd)) $fatal(1,"unexpected extra or invalid vector");', '$fclose(fd);', '#1;',
                 'if (errors == 0) $display("the lowering agrees with the trace");',
                 'else $fatal(1,"the lowering differs from the trace");', '$finish;', 'end', 'endmodule'])
    (bench / 'tb.v').write_text('\n'.join(body) + '\n')
    return count


if __name__ == '__main__':
    print(f'{generate(Path(sys.argv[1]))} streaming vectors')
