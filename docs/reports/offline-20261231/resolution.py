#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolate TX handshake properties, without assumptions on the stored data."""
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[3]
KEEP = ('ok toggle:', 'bad toggle:', 'sfd toggle:', 'ack toggle:',
        'one resolved frame', 'every resolution is acknowledged',
        'cancelled frames', 'one frame in flight', 'a frame in flight',
        'the last byte ends', 'nothing of an earlier')
REACH = ('a stamp is delivered', 'two stamps are delivered', 'a frame is resolved as truncated')


def subset(generator):
    rtl = subprocess.check_output([generator, 'tx_path'], text=True)
    for old, new in [
        ('assign hlast = readq[0];', 'assign hlast = $anyseq;'),
        ('assign have = (rptr != cpt);', 'assign have = $anyseq;'),
        ('assign invalid = (cancel2 & unres);', 'assign invalid = (cancel_any & unres);'),
        ('wire invalid;', 'wire invalid; (* anyseq *) reg cancel_any;'),
    ]:
        if rtl.count(old) != 1:
            raise ValueError(old)
        rtl = rtl.replace(old, new)
    lines = []
    for line in rtl.splitlines():
        if 'assume (' in line:
            continue
        if 'assert (' in line or 'cover (' in line:
            if not line.partition('// ')[2].startswith(KEEP + REACH):
                continue
        lines.append(line)
    design = '\n'.join(lines)
    if design.count('assert (') != len(KEEP) or design.count('cover (') != len(REACH):
        raise ValueError('unexpected selector properties')
    reset = (ROOT/'tools/formal/tx_path_reset.vh').read_text()
    return design.replace('endmodule', reset + 'endmodule\n')


def run(folder, design, mode, expected='PASS'):
    folder.mkdir(parents=True)
    # Restrict witness generation only. The proof leaves clocks and controls free.
    if mode == 'cover':
        design = design.replace('endmodule', '''
    reg [7:0] step = 0;
    always @($global_clock) begin
        step <= step + 1'b1;
        assume(clk == step[0] && clk_tx == step[0]);
        assume(rst == (step < 4));
        assume(hlast && have && sfd && tx_frames_ready && stamps_ready);
        assume(underrun == (step == 10));
    end
endmodule''')
    (folder/'store.v').write_text(design)
    (folder/'tx.sby').write_text(f"""[options]
mode {mode}
multiclock on
depth 150
timeout 110
[engines]
{'abc pdr' if mode == 'prove' else 'smtbmc z3'}
[script]
read_verilog -formal -DFORMAL store.v
hierarchy -top tx_path
proc
delete -output w:*
opt_clean -purge
prep -top tx_path
[files]
store.v
""")
    with (folder/'run.log').open('w') as stream:
        result = subprocess.run(['sby', 'tx.sby'], cwd=folder, stdout=stream, stderr=subprocess.STDOUT, timeout=120)
    verdict = folder/'tx'/expected
    if result.returncode != (0 if expected == 'PASS' else 2) or not verdict.is_file():
        raise ValueError((folder/'run.log').read_text()[-500:])
    if mode == 'cover' and verdict.read_text().count('reached cover statement') != len(REACH)+1:
        raise ValueError('lost witness')
    print(folder.name, 'PASS' if expected == 'PASS' else 'rejected', flush=True)


def main(generator, work):
    design = subset(generator)
    for task in ('prove', 'cover'):
        run(work/task, design, task)
    for name, old, new in [
        ('early', '(ak2 == par_w)', "1'b1"),
        ('ack', 'if (bad_e) begin\n        ack <= (~ack);', 'if (bad_e) begin\n        ack <= ack;'),
    ]:
        if design.count(old) != 1:
            raise ValueError(old)
        run(work/name, design.replace(old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
