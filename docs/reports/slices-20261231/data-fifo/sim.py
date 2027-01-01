#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Cycle comparisons of RTL and post-synthesis UNISIM models against the original."""
from pathlib import Path
import os
import re
import subprocess
import sys
from prepare import UDP, STORE, once

HERE = Path(__file__).resolve().parent


def store_tb():
    text = (HERE.parents[1]/'store-20261231/full.sv').read_text()
    text = once(text, 'arty_top_core_tx_path_store dut(', 'gold dut(')
    text = once(text, 'endmodule', (HERE/'tx.svh').read_text()+'\nendmodule')
    # Mark long local test words so non-zero tags are exercised after pointer wrap.
    return once(text, 'abort && index==n-1};', """abort && index==n-1};
            if (n>=24 && !abort) case(index)
                3: din[37:22]=16'h0800;
                5: din[13:6]=17;
                9: din[37:22]=123;
                10: din[16:14]=3;
            endcase""")


def simulate(root, module, mapped):
    unit = root/module
    dest = unit/('unisim' if mapped else 'rtl')
    dest.mkdir()
    flags = ['-DIPV4'] if module == UDP[0] else []
    if mapped:
        flags += ['-s','glbl','-y',Path(os.environ['XILINX_VIVADO'])/'data/verilog/src/unisims']
    tx = module == STORE
    (dest/'tb.sv').write_text(store_tb() if tx else (HERE/'udp.sv').read_text())
    with (dest/'compile.log').open('w') as stream:
        subprocess.run(['iverilog','-g2012','-s','full_store' if tx else 'compare',*flags,
                        '-o','sim','../gold.v','../mapped.v' if mapped else '../trial.v','tb.sv'],
                       cwd=dest,stdout=stream,stderr=subprocess.STDOUT,check=True)
    for phase in ([0,8,21,39] if tx else [0]):
        result = subprocess.run(['vvp','sim',f'+phase={phase}'],cwd=dest,stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT,text=True,timeout=180)
        log = dest/f'{phase}.log'
        log.write_text(result.stdout)
        if result.returncode or re.search('error|collision|warning',result.stdout,re.I):
            raise ValueError(log)
        if tx:
            counts, = re.findall(r'^COUNTS +(.+)$',result.stdout,re.M)
            counters = list(map(int,counts.split()))
            if len(counters)!=4 or min(counters)<=0:
                raise ValueError(log)
        else:
            counts, = re.findall(r'^PASS UDP (.+)$',result.stdout,re.M)
            counters = list(map(int,counts.split()))
        print(module,'mapped' if mapped else 'rtl',phase,*counters,sep=',',flush=True)


if __name__ == '__main__':
    root = Path(sys.argv[1]).resolve()
    names = sys.argv[2:]
    if names == [STORE]:
        print('unit,model,phase_ns,writer_edges,tx_edges,tagged,coincident_commit')
    elif names == list(UDP):
        print('unit,model,phase_ns,cycles,collision,output_pause,full_input,ends')
    else:
        sys.exit('choose the store or both UDP transmitters')
    for module in names:
        for mapped in [False,True]:
            simulate(root,module,mapped)
