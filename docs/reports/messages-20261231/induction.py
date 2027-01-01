# SPDX-License-Identifier: Apache-2.0
"""Local base and all-state transition checks on the generated RTL."""
from pathlib import Path
import re
import subprocess

HERE = Path(__file__).resolve().parent


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def module(rtl, name):
    unit, = re.findall(r'^module '+name+r'\b.*?^endmodule$', rtl, re.M | re.S)
    return unit


def free_memories(text):
    # Only for properties independent of array contents. No provisioned tables in the miter.
    text = re.sub(r'^  initial for .*?;$', '', text, flags=re.M)
    return re.sub(r'^  initial begin.*?^  end$', '', text, flags=re.M | re.S)


def prove(work, model, faulty=False, cuts='', probes=()):
    work.mkdir(parents=True)
    (work/'test.sv').write_text(model)
    script = """read_verilog -sv -noautowire test.sv
hierarchy -auto-top
flatten
proc
""" + ('cutpoint '+' '.join('w:'+n for n in cuts.split())+'\n' if cuts else '') + """
delete -output w:*
opt_clean -purge
memory_collect
cutpoint t:$mem_v2
opt_clean -purge
opt -full
check -assert
sat -timeout 80 -seq 1 -set legal 1 -prove invariant 1
setattr -unset init w:*
sat -timeout 80 -seq 2 -set legal 1 -set-at 1 invariant 1 -prove-skip 1 -prove invariant 1
"""
    for probe in probes:
        script += f'sat -timeout 80 -seq 1 -set legal 1 -set invariant 1 -set {probe} 1 -show {probe}\n'
    with (work/'log').open('w') as stream:
        r = subprocess.run(['yosys','-p',script], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    log = (work/'log').read_text()
    answers = re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log)
    count = log.count('SAT solving finished - model found:')
    if r.returncode or count != len(probes) or answers != ['SUCCESS', 'FAIL' if faulty else 'SUCCESS']:
        raise ValueError((work, answers, count, log[-300:]))
    print(work.parent.name, work.name, 'rejected' if faulty else 'PASS', flush=True)
