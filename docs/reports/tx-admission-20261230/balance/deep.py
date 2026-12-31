#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Fill the store before the final two families reach their grants."""
from pathlib import Path
import sys
import csv
import subprocess

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parents[1]/'tx-expiry-20261230/queue'))
from train import build, simulate, inspect, stimulus

top, work = map(lambda x:Path(x).resolve(), sys.argv[1:])
work.mkdir(parents=True, exist_ok=True)
model = work/'watch.v'
subprocess.run([sys.executable,HERE/'observe.py',top,model],check=True)
build(model,work,True)
out = csv.writer(sys.stdout,lineterminator='\n')
out.writerow('hold_ns echoes peak peak4 peak6 peak_eth drain hold sent dropped worst_error_ns'.split())
for size, hold in [(5,675000),(6,805000),(6,0)]:
    plan = ['n4']+(['e4','e6']*3)[:size]+['s6','n4','s4','n6']
    path=work/'mii.hex'
    echoes=stimulus(path,plan,1452,0)
    with path.open('a') as f:
        f.write('00\n' * 18000)
    lines=simulate(work,0,hold)
    row=inspect(lines,plan,echoes,hold,4000)
    (raw,)=[line for line in lines if line.startswith('BALANCE ')]
    cycles,peak,four,six,eth,drain,reserve,ok,abort,simul,left=map(int,raw.split()[1:])
    assert not left and not abort and row[3]+row[5]==5 and row[5]==int(bool(hold))
    assert abs(row[-1])<=100
    out.writerow([hold,size,peak,four,six,eth,drain,reserve,row[3],row[5],row[-1]])
    sys.stdout.flush()
