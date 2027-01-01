#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolated mapping experiments in copies of the generated board sources."""
from pathlib import Path
import shutil
import sys

UDP = ('arty_top_core_udp4_tx', 'arty_top_core_udp6_tx')
STORE = 'arty_top_core_tx_path_store'


def once(text, key, value):
    if text.count(key) != 1:
        raise ValueError(f'not a unique anchor: {key}')
    return text.replace(key, value)


def module(text, name):
    key = 'module '+name+'('
    if text.count(key) != 1:
        raise ValueError(name)
    return key + text.split(key)[1].split('endmodule')[0] + 'endmodule'


def completion(text):
    for desc in ('[75:0] cookies', '[17:0] baseline', '[64:0] targets'):
        declaration = '  (* ram_style = "distributed" *)\n  reg '+desc+' [0:63];'
        text = once(text, declaration, declaration.replace('distributed', 'block'))
    return text


def payload(text):
    decl = '  (* ram_style = "distributed" *)\n  reg [31:0] mem [0:31];'
    text = once(text, decl, decl.replace('distributed', 'block'))
    text = once(text, '        mem[n[6:2]] <= masked;\n', '')
    # Keep even the data on invalid cycles. Look ahead exactly one register edge.
    return once(text, '  assign pb = mem[sl0[6:2]];', """  wire [7:0] oc_next = rst_net ? 0 : send_o ? oc + 8'd4 : send_q ? 0 : oc;
  wire [7:0] offset_next = oc_next - 8'd8;
  wire [4:0] prefetch = offset_next[6:2];
  wire write_word = !rst_net && wr;
  wire forward = write_word && n[6:2] == prefetch;
  reg [31:0] fetched = 0, bypass = 0;
  reg forwarded = 0;
  always @(posedge clk_net) begin
    if (write_word) mem[n[6:2]] <= masked;
    if (!forward) fetched <= mem[prefetch];
    if (forward) bypass <= masked;
    forwarded <= forward;
  end
  assign pb = forwarded ? bypass : fetched;""")


def change(text, variant):
    if variant == 'completion':
        old = module(text, STORE)
        return once(text, old, completion(old))
    if variant != 'payload':
        raise ValueError(variant)
    for name in UDP:
        old = module(text, name)
        text = once(text, old, payload(old))
    return text


if __name__ == '__main__':
    source, dest = map(Path, sys.argv[1:3])
    dest.mkdir(parents=True)
    for filename in ['arty_reset.v', 'arty_top_board.v', 'files.f']:
        shutil.copyfile(source/filename, dest/filename)
    (dest/'arty_top.v').write_text(change((source/'arty_top.v').read_text(), sys.argv[3]))
