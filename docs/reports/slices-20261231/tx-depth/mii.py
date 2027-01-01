#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay ten offline MII cases with shadow reference queues on all twelve links."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from prepare import WIDTH

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'network-20261230/mix'))
import traffic


def watch(q, width):
    ch = f'dut.core.{q}_chan'
    return f"""
    generate if (1) begin : compare_{q}
        wire [{width-1}:0] data;
        wire ready,valid;
        integer pushes=0,held=0;
        arty_top_txhdl_chan #(.W({width})) orig({ch}.clk,{ch}.rst,
          {ch}.tx_data,{ch}.tx_valid,ready,data,valid,{ch}.rx_ready);
        always @(posedge {ch}.clk) if (!{ch}.rst) begin
            if ({{data,valid,ready}} !== {{{ch}.rx_data,{ch}.rx_valid,1'b1}} ||
                 (valid && {ch}.tx_valid)) $fatal(1,"{q} mismatch");
            if ({ch}.tx_valid) pushes <= pushes+1;
            if (valid && !{ch}.rx_ready) held <= held+1;
        end
        final $display("SLOT {q} %0d %0d",pushes,held);
    end endgenerate
    """


def simulate(spec):
    top, directory, phase, case = spec
    traffic.build(top, directory, phase)
    lines = traffic.simulate(directory, case)
    traffic.inspect(lines, case, phase, True)
    return lines


if __name__ == '__main__':
    gold, trial, work = map(Path, sys.argv[1:])
    traffic.MONITOR += ''.join(watch(n, w) for n, w in WIDTH.items()) + """
    integer ticks=0;
    always @(posedge dut.core.clk_net) ticks <= ticks+1;
    final $display("TICKS %0d",ticks);
    """
    work.mkdir()
    specs = [(top, work / f'{label}-{phase}-{case}', phase, case)
             for phase in (8,21) for case in traffic.CASES
             for label, top in [('ref',gold),('trial',trial)]]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(simulate, specs))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['phase_ns','case','cycles_net',*WIDTH])
    for i in range(0, len(specs), 2):
        lines = results[i]
        if lines != results[i+1]:
            raise ValueError(f'different transcripts {specs[i][2:]}')
        counts = {line.split()[1]: int(line.split()[2]) for line in lines if line.startswith('SLOT ')}
        cycles, = [int(x.split()[1]) for x in lines if x.startswith('TICKS ')]
        out.writerow([*specs[i][2:],cycles,*[counts[name] for name in WIDTH]])
