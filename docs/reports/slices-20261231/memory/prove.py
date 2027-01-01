#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inductive comparison with the actual generated two-slot FIFO. No input assumptions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys
from prepare import WIDTHS, replace


def module(source, name):
    body, = re.findall(r'^module '+name+r' #.*?^endmodule$', source, re.M | re.S)
    return body


def expose(body, expr, clean='1'):
    # Observation only. Keep the implementation and its initialization intact.
    ports, logic = body.split('\n);', 1)
    return (ports + ', output [W-1:0] observed, output clean\n);' +
            logic.replace('endmodule', 'assign observed = '+expr+';\nassign clean = ' +
                          clean+';\nendmodule'))


def model(base, work, kind):
    ref = (base/'synth/rtl/arty_top.v').read_text()
    actual = (work/kind/'synth/rtl/arty_top.v').read_text()
    if replace(ref, kind) != actual:
        raise ValueError('SFD top differs outside the four queues')
    for profile, target in [('after', 'input'), ('plain', 'plain')]:
        top = (base/profile/'arty_top.v').read_text()
        if replace(top, kind) != (work/kind/target/'arty_top.v').read_text():
            raise ValueError(profile)
        if module(top, 'arty_top_txhdl_chan') != module(ref, 'arty_top_txhdl_chan'):
            raise ValueError('different golden FIFO')
    original = expose(module(ref, 'arty_top_txhdl_chan'), 'tail')
    fifo = module(actual, 'metadata_'+kind)
    if kind == 'banks':
        candidate = expose(fifo, 'front ? bank0 : bank1', '!(push && pop && (front == slot))')
    else:
        candidate = expose(fifo, "mem[{1'b0,~front}]", 'mem[2] == 0 && mem[3] == 0')
    return original+'\n'+candidate+'\n'


def job(args):
    folder, source, kind, name, width = args
    folder.mkdir(parents=True)
    (folder/'fifo.v').write_text(source)
    (folder/'test.sv').write_text(f"""
module test(input clk, rst, offer, take, input [{width-1}:0] data);
    wire a_ready, b_ready, a_valid, b_valid, ignored, clean;
    wire [{width-1}:0] a, b, ta, tb;
    arty_top_txhdl_chan #(.W({width})) gold(clk,rst,data,offer,a_ready,a,a_valid,take,ta,ignored);
    metadata_{kind} #(.W({width})) trial(clk,rst,data,offer,b_ready,b,b_valid,take,tb,clean);
    always @* begin
        assert(clean);
        assert(a_ready == b_ready);
        assert(a_valid == b_valid);
        assert(a == b);
        assert(a_ready || a_valid);
        assert(a_ready || ta == tb);
        assert(b_valid || b == 0);
    end
    always @(posedge clk) begin
        cover(!rst && !a_ready && take && offer);
        cover(!rst && a_valid && a_ready && take && offer);
        cover(rst && !a_ready);
        cover(!rst && !a_ready && !take);
    end
endmodule
""")
    (folder/'equiv.sby').write_text("""[tasks]
prove
cover
[options]
prove: mode prove
cover: mode cover
depth 5
[engines]
smtbmc z3
[script]
read_verilog fifo.v
read_verilog -formal -sv test.sv
prep -top test -flatten
memory_map
opt_clean
check -assert
[files]
fifo.v
test.sv
""")
    log = folder/'result.log'
    with log.open('w') as stream:
        result = subprocess.run(['sby','equiv.sby'], cwd=folder, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=180)
    text = log.read_text()
    covers = re.findall(r'summary: +reached cover statement', text)
    if (result.returncode or text.count('DONE (PASS, rc=0)') != 2 or len(covers) != 4
            or 'successful proof by k-induction' not in text):
        raise ValueError(log)
    return f'{kind},{name},{width},PASS,{len(covers)}'


if __name__ == '__main__':
    base, work = map(lambda x: Path(x).resolve(), sys.argv[1:3])
    jobs = []
    for kind in sys.argv[3:]:
        source = model(base, work, kind)
        for name, width in WIDTHS.items():
            jobs.append((work/kind/'proof'/name, source, kind, name, width))
    if not jobs:
        raise ValueError('supply at least one variant')
    with ThreadPoolExecutor(4) as pool:
        print('variant,queue,bits,induction,covers')
        for line in pool.map(job, jobs):
            print(line)
