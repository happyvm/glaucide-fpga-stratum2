#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inductive full UDP TX comparison and independent protocol checks."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys
from prepare import UDP, once


def expose(text, seen):
    header, body = text.split('\n);', 1)
    return (header+', output [2047:0] observed\n);'+body.replace('endmodule',
            "assign observed = {" + ', '.join(seen) + "};\nendmodule"))


def miter(folder, name, fault):
    original = (folder/'gold.v').read_text()
    trial = (folder/'trial.v').read_text()
    regs = re.findall(r'^  reg (?:\[\d+:0\] )?(\w+) = ', original, re.M)
    if len(regs) not in (15,17) or 'oc' not in regs:
        raise ValueError(regs)
    observed = [*regs, 'pb', *(f'mem[{i}]' for i in range(32))]
    if fault == 'pause':
        trial = once(trial, "send_o ? oc + 8'd4", "is_out ? oc + 8'd4")
    if fault == 'collision':
        trial = once(trial, 'forwarded <= forward;', 'forwarded <= 0;')
    v4 = name == UDP[0]
    local = 'local_ip, ' if v4 else ''
    result = expose(original,observed)+'\n'+expose(trial,observed)+'\n'
    model = f"""
module compare(input clk, rst, offer, valid, grant, take, input [31:0] local_ip,
               input [{127 if v4 else 351}:0] req, input [37:0] payload);
    wire [2047:0] a_state,b_state;
    wire a_r, a_p, a_q, a_v, b_r, b_p, b_q, b_v;
    wire [{103 if v4 else 335}:0] a_req,b_req;
    wire [37:0] a_d,b_d;
    gold a(rst, clk, rst, req, offer, a_r, payload, valid, a_p, {local}a_req, a_q, grant, a_d, a_v, take, a_state);
    {name} b(rst, clk, rst, req, offer, b_r, payload, valid, b_p, {local}b_req, b_q, grant, b_d, b_v, take, b_state);
    always @* begin
        assert({{a_r,a_p,a_req,a_q,a_d,a_v}} == {{b_r,b_p,b_req,b_q,b_d,b_v}});
        {"assert(a_state == b_state);" if not fault else ""}
    end
endmodule
"""
    return result,model


def job(args):
    folder, name, mode = args
    task = folder/mode
    task.mkdir()
    fault = mode in ('pause','collision')
    if mode in ('induction','pause','collision'):
        source, harness = miter(folder, name, mode if fault else None)
        (task/'pair.v').write_text(source)
        (task/'test.sv').write_text(harness)
        script = 'read_verilog pair.v\nread_verilog -formal -sv test.sv\nprep -top compare -flatten'
        files = 'pair.v\ntest.sv'
    else:
        # Strengthen the induction step with assertions, never input restrictions.
        invariant = """always @* begin
    assert(!is_req || checksum != 0);
    assert(!is_coll || n[1:0] == 0);
    assert(st < 2 || st == 7 || n != 0);
    assert(n <= 128);
    assert(!is_out || (oc < n+8 && oc[1:0] == 0));
end
endmodule"""
        (task/'trial.v').write_text(once((folder/'trial.v').read_text(), 'endmodule', invariant))
        files = 'trial.v'
        script = 'read_verilog -formal -sv trial.v\nprep -top '+name+' -flatten'
    action = 'bmc' if fault else ('cover' if mode=='cover' else 'prove')
    depth = 16 if mode in ('cover','pause','collision') else 5
    cfg = f"""[options]
mode {action}
depth {depth}
timeout 150
[engines]
smtbmc z3
[script]
{script}
memory_map
opt_clean
check -assert
[files]
{files}
"""
    (task/'test.sby').write_text(cfg)
    with (task/'run.log').open('w') as stream:
        r = subprocess.run(['sby','test.sby'],cwd=task,stdout=stream,stderr=subprocess.STDOUT)
    log = (task/'run.log').read_text()
    if fault:
        if r.returncode!=2 or 'DONE (FAIL, rc=2)' not in log or 'failed assertion' not in log:
            raise ValueError(task)
        return name+','+mode+',rejected'
    if r.returncode or 'DONE (PASS, rc=0)' not in log:
        raise ValueError(task)
    if action=='cover' and len(re.findall(r'summary: +reached cover statement', log))!=2:
        raise ValueError(task)
    if action=='prove' and 'successful proof by k-induction' not in log:
        raise ValueError(task)
    return name+','+mode+',PASS'


if __name__ == '__main__':
    root = Path(sys.argv[1])
    jobs = [(root/n,n,m) for m in sys.argv[2:] for n in UDP]
    if not jobs:
        raise ValueError('missing proof modes')
    print('unit,check,result')
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(job, jobs):
            print(line,flush=True)
