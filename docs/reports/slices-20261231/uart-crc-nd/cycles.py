#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive both SFD modules with identical inputs and check the negative control."""
from pathlib import Path
import sys
import json
import subprocess

kind = sys.argv[2]
work = Path(sys.argv[1])/'proof/sfd'
ports = json.loads((work/'gold.json').read_text())['modules']['gold']['ports']
args = {'a': [], 'b': []}
decl, stimulus, checks = [], [], []
for name, port in ports.items():
    size = len(port['bits'])
    output = port['direction'] == 'output'
    if output:
        decl.append(f'wire [{size-1}:0] a_{name}, b_{name};')
        checks.append(f'a_{name} !== b_{name} || ^a_{name} === 1\'bx')
    else:
        decl.append(f'reg [{size-1}:0] {name}=0;')
        if name.startswith('rst'):
            stimulus.append(f'{name} = i % 997 == 0;')
        elif name != 'clk':
            stimulus.append(name + ' = {' + ','.join(['$urandom']*((size+31)//32)) + '};')
    for label in args:
        args[label].append(f'.{name}({label+"_" if output else ""}{name})')
regs = json.loads((work/'gold_step.json').read_text())['modules']['gold']['ports']
checks.extend(f'a.{p[2:]} !== b.{p[2:]}' for p in regs if p.startswith('Q_'))
test = ' ||\n'.join(checks)
if kind == 'fcs':
    stimulus.append("if (i%997 > 45 && i%997 < 140) begin inp_data[5:0]={4'hf,i%24==0,1'b0}; inp_valid=1; out_ready=1; end")
    cases = ['take && a.pad', 'padding', 'abort', 'pass', 'tail1']
    bad = ("(zero_word ? 32'b" + '0'*32, "(zero_word ? 32'b" + '0'*31+'1')
else:
    cases = ['ck2', 'ck3', 'req_go', 'send', 'resolve_take']
    bad = ('  assign nd_sum = ', "  assign nd_sum = 32'd1 + ")
counts = '\n'.join(f'if (a.{x}) n[{i}] = n[{i}] + 1;' for i,x in enumerate(cases))
tb = f"""module bench;
{chr(10).join(decl)}
gold a({','.join(args['a'])});
trial b({','.join(args['b'])});
integer i,j,n[0:4],stalls=0;
initial begin
    for(j=0;j<5;j=j+1) n[j]=0;
    for(i=0;i<50000;i=i+1) begin
        {chr(10).join(stimulus)}
        #1;
        if ({test}) $fatal(1,"mismatch before clock %0d", i);
        if (!rst_net && !rst) begin
            {counts}
            if (!out_ready) stalls=stalls+1;
        end
        clk=1; #1;
        if ({test}) $fatal(1,"mismatch after clock %0d", i);
        clk=0;
    end
    for(j=0;j<5;j=j+1) if(n[j]==0) $fatal(1,"missing case %0d",j);
    $display("PASS {kind} cycles=%0d ready_low=%0d {' '.join(x.replace(' && a.', '_')+'=%0d' for x in cases)}",i,stalls,n[0],n[1],n[2],n[3],n[4]);
end
endmodule
"""
(work/'cycles.sv').write_text(tb)
src = (work/'trial.v').read_text()
if src.count(bad[0]) != 1:
    raise ValueError(bad)
(work/'negative.v').write_text(src.replace(*bad))
for mode in ('trial','negative'):
    subprocess.run(['iverilog','-g2012','-s','bench','-o','run','cycles.sv','gold.v',mode+'.v'],
                   check=True,cwd=work)
    result = subprocess.run(['vvp','run'], cwd=work, text=True, capture_output=True)
    if mode == 'trial':
        if result.returncode or 'PASS' not in result.stdout:
            raise ValueError(result)
        print(result.stdout.strip())
    elif result.returncode and 'mismatch' in result.stdout:
        print(f'PASS {kind} negative control:', result.stdout.split('mismatch')[1].splitlines()[0].strip())
    else:
        raise ValueError(result)
