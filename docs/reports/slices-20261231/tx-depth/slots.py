#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the two queue implementations agree under the previously proved handshake."""
from pathlib import Path
import re
import sys
from prepare import PAIRS, WIDTH, replace
from prove import STATES, block, prove


def verify_guards(text, core):
    # Pin every functional use of ready. Each listed equation is insensitive
    # to the queue's ready input outside the phase proved in prove.py.
    guards = {
        'server': ['assign send_m = ((is_meta & (~stale)) & reply_meta_ready);'],
        'client': ['assign send_q4 = (((is_req & (~rebase_n)) & (~s_v6)) & req4_ready);',
                   'assign send_q6 = (((is_req & (~rebase_n)) & s_v6) & req6_ready);'],
        'route': ['assign room = (meta_data[352] ? req6_ready : req4_ready);',
                  'assign want = ((is_idle & meta_valid) & room);'],
        'arp': ['assign send_rep = ((t_idle & rep_pend) & hdr_ready);',
                'assign send_rq = (((t_idle & (~rep_pend)) & req_pend) & hdr_ready);'],
    }
    for family in '46':
        guards['uarb'+family] = ['assign take = ((is_idle & (r0_valid | q1)) & req_ready);']
        guards['udp'+family+'_tx'] = ['assign send_q = (is_req & ip_req_ready);']
        guards['ipv'+family+'_tx'] = ['assign take_h = ((is_idle & req_valid) & hdr_ready);']
    if set(guards) != set(STATES):
        raise ValueError('producer inventory')
    for unit, expected in guards.items():
        src = block(text, rf'^module arty_top_core_{unit}\(.*?^endmodule').split(');', 1)[1]
        inst = block(core, rf'^  arty_top_core_{unit} {unit}\(.*?^  \);')
        pins = re.findall(r'\.(\w+_ready)\((?:'+'|'.join(PAIRS)+r')_tx_ready\)', inst)
        if unit == 'route':
            pins.append('room')
        refs = [row.strip() for row in src.splitlines()
                if re.search(r'\b('+'|'.join(pins)+r')\b', row.split('//')[0])
                and 'assert (' not in row and row.strip() != 'wire room;']
        if not pins or refs != expected or not any(STATES[unit] in row for row in refs):
            raise ValueError((unit, refs))


def main(gold, candidate, work):
    text = gold.read_text()
    if candidate.read_text() != replace(text):
        raise ValueError('unexpected changes outside the twelve links')
    dut = '\n'.join(block(text, rf'^module arty_top_txhdl_chan{suffix} #.*?^endmodule')
                    for suffix in ('', '_event'))
    core = block(text, r'^module arty_top_core\(.*?^endmodule')
    verify_guards(text, core)
    for queue in PAIRS:
        refs = [row.strip() for row in core.splitlines() if re.search(rf'\b{queue}_tx_ready\b', row)]
        other = [r for r in refs if not r.startswith(('wire ','.tx_data(', 'if (!rst_net'))]
        if queue == 'cq4':
            other.remove('cq4_tx_valid & cq4_tx_ready,')
        if len(other) != 1 or not re.fullmatch(rf'\.\w+_ready\({queue}_tx_ready\),?',other[0]):
            raise ValueError(other)
    for width in sorted(set(WIDTH.values())):
        dest = work / str(width)
        dest.mkdir(parents=True)
        (dest/'dut.v').write_text(dut)
        (dest/'test.sv').write_text(f"""module test(input clk, rst, push, pop, input [{width-1}:0] data);
wire [{width-1}:0] a,b;
wire v,w,r,s;
arty_top_txhdl_chan #(.W({width})) orig(clk,rst,data,push,r,a,v,pop);
arty_top_txhdl_chan_event #(.W({width})) slot(clk,rst,data,push,s,b,w,pop);
always @(posedge clk) begin
    assume(rst || !push || !v);
    assert(v == w && a == b);
    assert(r && (s == !v));
    assert(rst || !push || (s && r));
end
endmodule
""")
        prove(dest)


if __name__ == '__main__':
    main(*map(Path,sys.argv[1:]))
