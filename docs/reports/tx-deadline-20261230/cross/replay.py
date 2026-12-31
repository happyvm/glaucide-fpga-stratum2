#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Verify the SYS to TX return path for v8 reply cancellations."""
import argparse
import hashlib
from pathlib import Path
import re
import runpy
import sys
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
OLD = HERE.parents[1]/'tx-expiry-20261230/store'
sys.dont_write_bytecode = True
sys.path.insert(0, str(OLD))
previous = runpy.run_path(str(OLD/'replay.py'))
import proof


def crossing(top, work, decision):
    src = proof.extract(top)
    model = src+re.sub(r'\blate\b', decision, (HERE/'cross.svh').read_text())
    folder = work/'cross'
    folder.mkdir(exist_ok=True, parents=True)
    (folder/'stage.sv').write_text(model)
    for mode, engine in [('prove', 'abc pdr'), ('cover', 'smtbmc z3')]:
        (folder/f'{mode}.sby').write_text(f"""[options]
mode {mode}
multiclock on
depth 222
{"aigsmt z3" if mode == "prove" else ""}
[engines]
{engine}
[script]
read_verilog -formal -sv -noautowire {"-DDIRECTED" if mode == "cover" else ""} stage.sv
hierarchy -top {proof.MODULE}
proc
delete -output w:*
select -assert-count 5 w:have w:hlast w:pending w:reply w:{decision}
cutpoint w:have w:hlast w:pending w:reply w:{decision}
opt_clean -purge
prep -top {proof.MODULE}
[files]
stage.sv
""")
        proof.run(folder, mode, ['sby','-f','-j','1',f'{mode}.sby'])


def counters(folder, assertions, witnesses, assumptions):
    model = (folder/'prove/model/design.il').read_text()
    assert model.count('parameter \\FLAVOR "assert"') == assertions
    assert model.count('parameter \\FLAVOR "assume"') == assumptions
    # PDR reports one joint property. The cover XML has one record per goal.
    assert (folder/'prove/status').read_text().split()[0] == 'PASS'
    assert 'engine_0 (abc pdr) returned PASS' in (folder/'prove/PASS').read_text()
    path = folder/'cover'
    assert (path/'status').read_text().split()[0] == 'PASS'
    rows = ET.parse(path/'cover.xml').findall(".//testcase[@type='COVER']")
    assert len(rows) == witnesses and not any(len(item) for item in rows)
    assert all((path/r.attrib['tracefile']).is_file() for r in rows)
    stage = (folder/'stage.sv').read_text().splitlines()
    hits = re.findall(r'at stage.sv:(\d+)\..*? step (\d+)', (path/'PASS').read_text())
    assert len({line for line, step in hits}) == witnesses
    name = 'capture' if folder.name == 'work' else folder.name
    lines = [f'{name}, {assertions} assertions, {witnesses} témoins']
    for line, step in sorted(hits, key=lambda hit: int(hit[0])):
        lines.append(f'pas {step}, {stage[int(line)-1].strip()}')
    return lines


def mutations(work, decision):
    folder = work/'cross'
    initial = (folder/'stage.sv').read_text()
    cfg = (folder/'cover.sby').read_text().replace('mode cover', 'mode bmc\nexpect fail')
    cfg = cfg.replace('depth 222', 'depth 70')
    cases = [('drop_late', '(pending | (sfd_e & late))', 'pending', 'assert(expire =='),
             ('level', '(pending | (sfd_e & late))', '(pending | late)', 'assert(expire =='),
             ('extra_tx', 'assign invalid = (cancel2 & unres);',
              'reg cancel3 = 0; always @(posedge clk_tx) cancel3 <= cancel2;\n'
              '  assign invalid = (cancel3 & unres);', 'assert(mute == decision)')]
    lines = []
    for case, before, after, required in cases:
        before = re.sub(r'\blate\b', decision, before)
        after = re.sub(r'\blate\b', decision, after)
        out = work/case
        out.mkdir(exist_ok=True)
        assert initial.count(before) == 1
        src = initial.replace(before, after)
        (out/'stage.sv').write_text(src)
        (out/'fault.sby').write_text(cfg)
        logs = proof.run(out, 'mutant', ['sby','-f','-j','1','fault.sby'])
        assert (out/'fault/status').read_text().split()[0] == 'FAIL'
        assert (out/'fault/engine_0/trace.vcd').stat().st_size
        failed = re.findall(r'Assert failed in .*?: stage.sv:(\d+)\.', logs)
        target, = [src.splitlines()[int(n)-1].strip() for n in failed
                   if required in src.splitlines()[int(n)-1]]
        lines.append(f'contre-exemple {case}, {target}')
    return lines


def summary(work, decision):
    lines = []
    lines.extend(counters(work/'heartbeat', 5, 3, 1))
    lines.extend(counters(work/'cross', 13, 7, 2))
    lines.extend(counters(work/'capture/work', 30, 5, 1))
    tail = previous['previous'].tail_results(work)
    assert tail == ['gaps induction k=2, 99 assertions', 'continuous induction k=2, 103 assertions']
    lines.extend(tail)
    for name in ['tail.csv', 'expiry.csv']:
        assert (work/name).read_bytes() == (OLD/name).read_bytes()
        lines.append(f'{name} identique')
    overlap = 'overlap ok=220 next_word=221 end=228 next_internal_sfd=268'
    assert overlap in (work/'tail/run.log').read_text().splitlines()
    lines.append(overlap)
    lines.extend(mutations(work, decision))
    lines.extend(previous['previous'].controls(work))
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--same', action='append', type=Path, default=[])
    parser.add_argument('--decision', choices=('late', 'missed'), default='late')
    parser.add_argument('--only', choices=('cross','tail','capture','heartbeat'))
    args = parser.parse_args()
    top = args.rtl.resolve()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    signature = previous['signature'](top)
    lines = []
    for path in [top] + args.same:
        assert previous['signature'](path) == signature
        lines.append(f'{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.parent.name}/{path.name}')
    for name in ['heartbeat', 'cross', 'tail', 'capture']:
        if args.only and args.only != name:
            continue
        if name == 'heartbeat':
            proof.crossing(top, work, name)
        elif name == 'cross':
            crossing(top, work, args.decision)
        else:
            previous[name](top, work)
    if not args.only:
        lines.extend(summary(work, args.decision))
        (work/'results.txt').write_text('\n'.join(lines)+'\n')
        print(*lines, sep='\n')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
