#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check word conservation and the commit frontier of the generated TX store."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
UNIT = 'arty_top_core_tx_path_store'


def once(text, before, after):
    if text.count(before) != 1:
        raise ValueError(before)
    return text.replace(before, after)


def build(top):
    module, = re.findall(r'^module '+UNIT+r'\(.*?(?=^endmodule$)', top.read_text(), re.M | re.S)
    # Synchronous product. Independent enables permit either clock, both or
    # neither at each step. Simultaneous edges sample the old state.
    module = once(module, 'always @(posedge clk) begin', 'always @(posedge clk) if (f_w) begin')
    module = once(module, 'always @(posedge clk_tx) begin', 'always @(posedge clk) if (f_r) begin')
    module = once(module, '  input clk,', '  input clk, input f_w, input f_r, input allow, input cookies_full,')
    module = once(module, "assign cookie_full = ((cookie_wr ^ cookie_rd) == 7'h40);",
                  'assign cookie_full = cookies_full;')
    module = once(module, 'assign can = ((have & read_valid) & (busy | free));',
                  'assign can = ((have & read_valid) & allow);')
    # No reliance on initial RAM values. The control reset does not clear RAM.
    module = once(module, 'initial for (mem_i = 0; mem_i < 1024; mem_i = mem_i + 1) mem[mem_i] = 0;', '')
    # Simultaneous reads of the location being written are unconstrained.
    module = once(module, 'readq <= mem[read_at[9:0]];',
                  'readq <= f_w && wr && read_at[9:0] == wptr[9:0] ? collision_data : mem[read_at[9:0]];')
    module = once(module, '  input rst_tx,', '  input rst_tx, input [34:0] collision_data,')
    return '`undef FORMAL\n'+module+(HERE/'store.svh').read_text()+'\nendmodule\n'


def run(work, text, task='prove', depth=3, fail=False, covers=None, defines='', unit=UNIT):
    work.mkdir(parents=True)
    (work/'store.sv').write_text(text)
    (work/'test.sby').write_text(f"""[options]
mode {task}
depth {depth}
timeout 180
[engines]
smtbmc z3
[script]
read_verilog -formal -sv -noautowire {defines} store.sv
hierarchy -top {unit}
{"flatten" if unit == "drain" else ""}
proc
delete -output w:*
opt_clean -purge
prep -top {unit}
check -assert
[files]
store.sv
""")
    with (work/'log').open('w') as stream:
        r = subprocess.run(['sby', 'test.sby'], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    result = work/'test'/('FAIL' if fail else 'PASS')
    if r.returncode != (2 if fail else 0) or not result.is_file():
        raise ValueError((work/'log').read_text()[-620:])
    if fail and 'failed assertion' not in result.read_text():
        raise ValueError('missing assertion counterexample')
    if covers is not None and result.read_text().count('reached cover statement') != covers:
        raise ValueError('missing witness')
    print(work.name, 'rejected' if fail else 'PASS', flush=True)


def main(top, work):
    design = build(top)
    run(work/'data', design, depth=2)
    run(work/'progress', design, depth=2, defines='-DPOINTERS -DPROGRESS')
    run(work/'cover', design, 'cover', 18, covers=9, defines='-DWITNESSES -DPROGRESS')
    for name, old, new in [
        ('write', 'mem[wptr[9:0]] <=', "mem[wptr[9:0] ^ 10'd1] <="),
        ('prefetch', 'assign read_at = (snd ? rp1 : rptr);', 'assign read_at = rptr;'),
        ('end', "frames_data[1]});", "~frames_data[1]});"),
        ('length', "sl3[1:0]} << 35'h1", "2'b11} << 35'h1"),
        ('rewind', 'wptr <= cptr;', 'wptr <= wptr1;'),
        ('open', 'cx <= cptr;', 'cx <= wptr;'),
        ('credit', 'rb <= rs_n;', 'rb <= f_rg1;'),
        ('stuck', 'assign offer = (hs_idle & (cx != cptr));', 'assign offer = 0;'),
        ('tight', 'remaining <= 9', 'remaining <= 8'),
    ]:
        run(work/name, once(design, old, new), 'bmc', 14, True, defines='-DPROGRESS')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
