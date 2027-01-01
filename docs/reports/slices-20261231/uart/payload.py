#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare every byte for an arbitrary SFD snapshot on the UART byte schedule."""
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile

FILE = 'rtl/hdl/arty_debug_uart.v'
REF = sp.check_output(['git', 'show', '5af99c3:' + FILE], text=True)
DUT = Path(sys.argv[1] if len(sys.argv) > 1 else FILE).read_text()


# Only the payload registers and logic between sample_status and tx may differ.
def split(text):
    head, tail = text.split('    reg [32 * FIELDS-1:0] ')
    regs, tail = tail.split('    reg [INDEX_BITS-1:0] index;')
    common, tail = tail.split('    wire sample_status = ')
    sample, tail = tail.split('\n', 1)
    logic, rest = tail.split('    assign tx = serial[0];')
    unchanged = head, re.sub(r'//[^\n]*', '', common).split(), sample, rest
    return unchanged, 'reg [32 * FIELDS-1:0] ' + regs + logic


common, before = split(REF)
other, after = split(DUT)
if common != other or before == after:
    raise ValueError('unexpected changes outside payload, or missing candidate')

# The controller, event counters and serializer are identical. Cut the payload
# at their connections. Keep the two sets of data registers independent.
header = '''
module payload(input clk, rst, sample_status, start_report, active,
               input [3:0] bits_left, input [9:0] index, input [3:0] column,
               input [2:0] phy_snapshot, input [1023:0] counts, input [1439:0] status,
               output mismatch);
localparam EVENTS=32, STATUS_WORDS=45, FIELDS=77, LINE_BYTES=697, REPORT_CYCLES=50000000;
'''
before = re.sub(r'\b(digit|hex|next_byte)\b', r'old_\1', before)
rtl = header + before + after + 'assign mismatch = old_next_byte != next_byte;\nendmodule\n'
with tempfile.TemporaryDirectory() as work:
    path = Path(work)
    (path/'payload.v').write_text(rtl)
    sp.run(['yosys', '-q', '-p', 'read_verilog payload.v; prep -top payload; '
            'formalff -clk2ff; write_functional_smt2 step.smt2'], cwd=path, check=True)
    smt = (path/'step.smt2').read_text().split('(declare-const payload-initial')[0]

# Arbitrary starting state. Two sampling clocks then one step per launch.
# The idle cycles between launches do not enable any data register.
inputs = re.findall(r'\(payload_Inputs_(\w+) \(_ BitVec (\d+)\)\)', smt)
names = {'clk','rst','sample_status','start_report','active','bits_left','index',
         'column','phy_snapshot','counts','status'}
if {name for name, width in inputs} != names:
    raise ValueError(inputs)
program = [smt, '(declare-const s0 payload_State)', '(declare-const phy (_ BitVec 3))']
# Arbitrarily many intervening clocks may be omitted only if neither
# implementation changes its payload state while serial is busy.
program.extend(['(declare-const busy payload_Inputs)', '(push)',
                '(assert (= (payload_Inputs_rst busy) #b0))',
                '(assert (= (payload_Inputs_sample_status busy) #b0))',
                '(assert (= (payload_Inputs_start_report busy) #b0))',
                '(assert (distinct (payload_Inputs_bits_left busy) #x0))',
                '(assert (distinct (second (payload busy s0)) s0))',
                '(check-sat)', '(pop)'])
checks = []
for i in range(-2, 697):
    n = i + 2
    values = dict(clk=1, rst=0, sample_status=int(i == -2), start_report=int(i == -1),
                  active=int(i >= 0), bits_left=0, index=max(i, 0), column=max(i-4, 0) % 9,
                  phy_snapshot='phy')
    for key, width in [('counts',1024), ('status',1440)]:
        values[key] = f'{key}{n}'
        program.append(f'(declare-const {key}{n} (_ BitVec {width}))')
    args = ' '.join(f'(_ bv{values[k]} {w})' if isinstance(values[k], int) else values[k]
                    for k, w in inputs)
    program.append(f'(define-fun p{n} () (Pair payload_Outputs payload_State) '
                   f'(payload (payload_Inputs {args}) s{n}))')
    program.append(f'(define-fun s{n+1} () payload_State (second p{n}))')
    if i >= 0:
        checks.append(f'(= (payload_Outputs_mismatch (first p{n})) #b1)')
program.extend(['(assert (or ' + ' '.join(checks) + '))', '(check-sat)'])
result = sp.run(['z3', '-in', '-T:90', '-memory:1536'], text=True, input='\n'.join(program),
                stdout=sp.PIPE)
if result.returncode or result.stdout.split() != ['unsat', 'unsat']:
    raise SystemExit(result.stdout[:1000] or 'solver failed')
print('PASS SFD payload: stable while busy without capture, 697 launches, 2464 symbolic bits + PHY')
