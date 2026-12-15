# SPDX-License-Identifier: Apache-2.0
'''Check two invariants and a checksum identity on split32. Requires Yosys.
Run with python3 audit_bounds.py path/to/arty_top.v. Set YOSYS if needed.
All probes and the local synthesis variants exist only in a temporary directory.
'''
import collections
import functools
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile


def extract(name):
    match = re.search(r'^module ' + name + r'\(.*?^endmodule', rtl, re.M | re.S)
    if not match:
        raise ValueError(name)
    return match.group()


def once(rtl_text, old, new):
    if rtl_text.count(old) != 1:
        raise ValueError(old)
    return rtl_text.replace(old, new)


def yosys(code, command, top=None):
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        (path / 'unit.v').write_text(code)
        run = subprocess.run(
            [os.environ.get('YOSYS', 'yosys'), '-Q', '-T', '-p',
             'read_verilog -sv unit.v; ' + command],
            cwd=path, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if run.returncode:
            raise RuntimeError(run.stdout[-3000:])
        if (path / 'mapped.json').exists():
            mapped = json.loads((path / 'mapped.json').read_bytes())['modules'][top]
            cells = mapped['cells']
            counts = collections.Counter(c['type'] for c in cells.values())
            result = {k: v for k, v in sorted(counts.items()) if k.startswith(('LUT', 'FD', 'CARRY'))}
            # Logical depth only. Do not equate this with post-route delay.
            drivers = {c['connections']['O'][0]: c for c in cells.values()
                       if c['type'].startswith('LUT')}
            result['lut_count'] = len(drivers)
            if counts['CARRY4']:
                return result

            @functools.lru_cache(None)
            def depth(bit):
                if bit not in drivers:
                    return 0
                return 1 + max(depth(bits[0]) for port, bits in drivers[bit]['connections'].items()
                               if port.startswith('I'))

            d_inputs = {c['connections']['Q'][0]: c['connections']['D'][0] for c in cells.values()
                        if c['type'].startswith('FD')}
            if top == prefix:
                result['sum_d_lut_levels_lsb_first'] = [
                    depth(d_inputs[bit]) for bit in mapped['netnames']['sum']['bits']]
            result['max_d_lut_levels'] = max(map(depth, d_inputs.values()))
            return result
        if 'Induction step proven: SUCCESS' in run.stdout:
            return 'induction PASS'
        if 'SAT proof finished - no model found: SUCCESS' in run.stdout:
            return 'SAT PASS'
        raise RuntimeError(run.stdout[-1200:])


def prove(name, legal, invariant):
    code = once(extract(name), '\n);', ', output legal, output invariant\n);')
    code = once(code, 'endmodule', f'assign legal = {legal};\nassign invariant = {invariant};\nendmodule')
    return yosys(code, f'prep -top {name}; flatten; opt; '
                 'sat -set legal 1 -prove invariant 1 -tempinduct -seq 1 -maxsteps 4 -verify')


rtl = Path(sys.argv[1]).read_bytes()
result = {'rtl_sha256': hashlib.sha256(rtl).hexdigest()}
rtl = rtl.decode()
prefix = 'arty_top_core_ipv4_rx_prefix'
# No assumption about data, ready, idle cycles, reset or the keep of a final beat.
# Each accepted non-final header beat is full. A partial last beat also contributes
# at most two words. Bound the partial sum in each reachable header position.
limits = ' || '.join(f'(count == {4*i} && sum <= {131070*i})' for i in range(5))
result['ipv4'] = prove(prefix, "!inp_valid || inp_data[1] || inp_data[5:2] == 15",
                       f'(count <= 20 && sum <= 655350 && (st != 0 || ({limits})))')
# Even before clamping, INCR +/- 2^31 fits in 38 unsigned bits.
result['increment'] = prove('arty_top_core_clock', "1'b1", 'p_inc[95:38] == 0')
# Compare only the generated extractor, with all output bits observed in both runs.
# This is not a measurement of timing or area for the complete implementation.
base = extract(prefix)
smaller = once(base, 'reg [31:0] sum =', 'reg [19:0] sum =')
smaller = once(smaller, '{data, sum}', "{data, {12'b0, sum}}")
classifier = 'arty_top_core_ipv4_rx_core'
ip = extract(classifier)
old = ("((csum_ok_x1_i2 == 32'b00000000000000001111111111111111) | "
       "(csum_ok_x1_i2 == 32'b00000000000000011111111111111110))")
new = "((csum_ok_acc_i1[15:0] == ~csum_ok_acc_i1[31:16]) | (&csum_ok_acc_i1))"
# Compare the actual predicate before it is ANDed with the other admission tests.
probe = once(ip, '\n);', ', output invariant\n);')
probe = once(probe, 'endmodule', f'assign invariant = {old} == {new};\nendmodule')
result['checksum_all_u32'] = yosys(probe, f'prep -top {classifier}; flatten; opt; '
                                  'sat -seq 1 -prove invariant 1 -verify')
for name, top, unit in [('original', prefix, base), ('sum20', prefix, smaller),
                        ('ip_original', classifier, ip),
                        ('ip_complement', classifier, once(ip, old, new))]:
    result[name] = yosys(unit, f'synth_xilinx -top {top} -family xc7 -flatten '
                        '-nocarry -nowidelut -noiopad -noclkbuf; write_json mapped.json', top)
clock = 'arty_top_core_clock'
base_clock = extract(clock)
inc38 = once(base_clock, 'reg [95:0] p_inc =', 'reg [37:0] p_inc =')
inc38 = once(inc38, '1 ? p_inc : raw_inc', "1 ? {58'b0, p_inc} : raw_inc")
for name, unit in [('clock_original', base_clock), ('clock_inc38', inc38)]:
    result[name] = yosys(unit, f'synth_xilinx -top {clock} -family xc7 -flatten '
                        '-nowidelut -noiopad -noclkbuf; write_json mapped.json', clock)
print(json.dumps(result, indent=2))
