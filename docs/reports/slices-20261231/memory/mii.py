#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local MII replay with passive copies of the reference FIFO at all four boundaries."""
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import runpy
import subprocess
import sys
from prepare import WIDTHS

HERE = Path(__file__).resolve().parent
bench = runpy.run_path(str(HERE.parent/"open6m/replay.py"))
CLOCK, WATCH, once, run, traffic, watch = (bench[k] for k in ("CLOCK","WATCH","once","run","traffic","watch"))


def shadow(name, width):
    fifo = f'dut.core.{name}_chan'
    return f"""
    generate if (1) begin : check_{name}
        wire ready, valid;
        wire [{width-1}:0] value;
        arty_top_txhdl_chan #(.W({width})) gold(
            {fifo}.clk, {fifo}.rst, {fifo}.tx_data, {fifo}.tx_valid, ready,
            value, valid, {fifo}.rx_ready);
        always @(posedge {fifo}.clk)
            if ({{ready,valid,value}} !== {{{fifo}.tx_ready,{fifo}.rx_valid,{fifo}.rx_data}})
                $fatal(1,"{name} cycle mismatch");
    end endgenerate
    """


def build(top, folder):
    folder.mkdir(parents=True)
    tb = once(traffic.bench.TB.read_text(), 'initial begin #8; forever #20 tx = !tx; end', CLOCK)
    monitors = WATCH + ''.join(map(watch, ('u6m','n6m','s6m')))
    monitors += ''.join(shadow(k, w) for k, w in WIDTHS.items())
    monitors += """
    integer measured=0;
    always @(posedge net) measured <= measured+1;
    final $display("CYCLES %0d", measured);
    """
    (folder/'tb.sv').write_text(once(tb, 'endmodule', monitors+'endmodule'))
    (folder/'leap.sv').write_text(traffic.replay.LEAP.read_text().replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', *traffic.replay.ordinary_flags(top),
                    '-DGLAUCIDE_SEPARATE_PHY_RESET', '-DCHECK_METADATA',
                    '-s', 'observe', '-s', 'arty_channels_tb', '-o', 'sim2',
                    top, 'leap.sv', 'tb.sv'], cwd=folder, check=True, timeout=60)


def main(base, work, variants):
    scenarios = [(phase, pause, early) for phase in (8,21)
                 for pause,early in [(0,1),(1,0),(1,1),(1,3)]]
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('profile,phase_ns,pause,early,cycles,tx_nibbles,full_open6m,u6m,open6m,n6m,s6m'.split(','))
    for profile in ('plain','after'):
        folders = []
        for name in ['gold', *variants]:
            top = (base/profile if name == 'gold' else work/name/('plain' if profile == 'plain' else 'input'))
            folder = work/'replay'/profile/name
            build(top/'arty_top.v', folder)
            folders.append(folder)
        jobs = [(folder, *case, 2) for case in scenarios for folder in folders]
        with ThreadPoolExecutor(6) as pool:
            result = list(pool.map(run, jobs))
        totals = [0]*4
        for i, case in enumerate(scenarios):
            batch = result[i*len(folders):(i+1)*len(folders)]
            path = '-'.join(map(str, (*case, 2)))
            logs = [(f/path/'trace.log').read_bytes() for f in folders]
            if any(row != batch[0] for row in batch) or len(set(logs)) != 1:
                raise ValueError(f'changed trace: {profile} {path}')
            cycles, = [int(x.split()[1]) for x in logs[0].splitlines() if x.startswith(b'CYCLES ')]
            _, _, second, full, wire, (u,n,s) = batch[0]
            counts = [u, second, n, s]
            totals = [x+y for x,y in zip(totals, counts)]
            writer.writerow([profile,*case,cycles,len(wire),full,*counts])
        if profile == 'plain' and not all(totals):
            raise ValueError('missing tail exercise')


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) < 4:
        sys.exit('usage: python3 replay.py base work variant ...')
    main(Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve(), sys.argv[3:])
