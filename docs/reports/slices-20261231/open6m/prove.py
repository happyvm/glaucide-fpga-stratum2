#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check whether open6m can ever accept a second descriptor with its head stalled."""
from pathlib import Path
import re
import subprocess
import sys


def build(top, work):
    text = top.read_text()

    def one(pattern):
        value, = re.findall(pattern, text, re.M | re.S)
        return value

    modules = ['arty_top_txhdl_chan', 'arty_top_core_unreachable6', 'arty_top_core_udp6_rx',
               'arty_top_core_udp6_rx_checksum', 'arty_top_core_udp6_rx_core']
    source = '\n'.join(one('^module '+name+r'\b.*?^endmodule$') for name in modules)
    wires = one(r'^  wire \[432:0\] open6m_tx_data;.*?^  arty_top_txhdl_chan [^\n]* open6p_chan\(.*?^  \);')
    instances = one(r'^  arty_top_core_unreachable6 unreachable6\(.*?^  arty_top_core_udp6_rx udp6_rx\(.*?^  \);')
    listen = one(r'^  assign udp6_rx_tie1 = [^;]*;')
    if '#(.W(273)) open6m_chan(' not in wires or '#(.W(38)) open6p_chan(' not in wires:
        raise ValueError('unexpected FIFO implementation')
    model = """module test(input clk_net,rst_net, input [487:0] u6m_rx_data,input u6m_rx_valid,
    input [37:0] u6p_rx_data,input u6p_rx_valid,input n6m_tx_ready,n6p_tx_ready,
    input ie6r_rx_valid,ie6p_rx_valid,ic6r_tx_ready,ic6p_tx_ready,
    input [335:0] ie6r_rx_data, input [37:0] ie6p_rx_data);
wire rst = rst_net;
wire u6m_rx_ready,u6p_rx_ready,n6m_tx_valid,n6p_tx_valid;
wire [432:0] n6m_tx_data;
wire [37:0] n6p_tx_data,ic6p_tx_data;
wire [335:0] ic6r_tx_data;
wire [15:0] udp6_rx_tie1;
wire ie6r_rx_ready,ie6p_rx_ready,ic6r_tx_valid,ic6p_tx_valid;
""" + listen+'\n'+wires+'\n'+instances+"""
wire push = open6m_tx_valid && open6m_tx_ready;
wire occupied = open6m_rx_valid && !open6m_rx_ready;
wire need_two = occupied && push;
reg first_was_last = 0;
always @(posedge clk_net) begin
    if (rst_net) first_was_last <= 0;
    else if (push) first_was_last <= open6p_tx_data[1];
end
always @(posedge clk_net) if (!rst_net) begin
`ifdef REACH
    cover(need_two);
    cover(need_two && !open6p_tx_data[1]);
`elsif SINGLE
    assert(!need_two);
`else
    assert(!need_two || (open6p_rx_valid && open6p_rx_data[1] && first_was_last));
    assert(!push || (open6p_tx_valid && open6p_tx_ready));
`endif
end
endmodule
"""
    work.mkdir()
    (work/'dut.v').write_text(source)
    (work/'test.sv').write_text(model)


def run(work, task, mode, flag):
    engine = 'abc pdr' if mode == 'prove' else 'smtbmc z3'
    # Only the monitor uses FORMAL. No protocol assumptions in the DUT.
    (work/(task+'.sby')).write_text(f"""[options]
mode {mode}
depth 20
[engines]
{engine}
[script]
read_verilog dut.v
read_verilog -formal -sv {flag} test.sv
prep -top test -flatten
[files]
dut.v
test.sv
""")
    log = work/(task+'.log')
    with log.open('w') as stream:
        result = subprocess.run(['sby', task+'.sby'], cwd=work, stdout=stream,
                                stderr=subprocess.STDOUT, timeout=180)
    text = log.read_text()
    if task == 'single':
        steps = re.findall(r'summary: +failed assertion test\..* step (\d+)', text)
        if result.returncode != 2 or 'DONE (FAIL, rc=2)' not in text or len(steps) != 1:
            raise ValueError(log)
        print('single FAIL step', steps[0])
    else:
        if result.returncode or 'DONE (PASS, rc=0)' not in text:
            raise ValueError(log)
        if task == 'reach' and len(re.findall(r'summary: +reached cover statement', text)) != 2:
            raise ValueError(log)
        print(task, 'PASS')


if __name__ == '__main__':
    top, work = map(Path, sys.argv[1:])
    build(top, work)
    run(work, 'bound', 'prove', '')
    run(work, 'reach', 'cover', '-DREACH')
    run(work, 'single', 'bmc', '-DSINGLE')
