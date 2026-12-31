#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative controls. Each witness must pass first on the unmodified DUT."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

from replay import HERE, MODULE, Obs, validate


def run(rtl, call, expected):
    bench, suffix = (HERE / 'bench.sv').read_text().split('    integer k, p, m, front;')
    if 'initial begin' not in suffix:
        raise ValueError('bench entry point not found')
    with tempfile.TemporaryDirectory() as work:
        (Path(work) / 'dut.v').write_text(rtl)
        (Path(work) / 'one.sv').write_text(bench + f'    initial begin {call}; end\nendmodule\n')
        subprocess.run(['iverilog', '-g2012', '-DLEAPS', '-s', 'bench', '-o', 'sim',
                        'dut.v', 'one.sv'], cwd=work, check=True)
        proc = subprocess.run(['vvp', 'sim'], cwd=work, stdout=subprocess.PIPE,
                              text=True, timeout=10)
        if proc.returncode:
            if expected and proc.returncode == 1 and 'FATAL:' in proc.stdout and expected in proc.stdout:
                return
            raise RuntimeError(proc.stdout[-1000:])
        if call.startswith('scenario'):
            tag, *items = proc.stdout.split()
            if tag != 'OBS':
                raise ValueError(proc.stdout)
            row = Obs(*map(int, items))
            try:
                validate(row, False)
            except ValueError as exc:
                if expected and str(exc).startswith(expected):
                    return
                raise
        else:
            witnesses = {'idle_notice(0,1)': 'IDLE 0 1', 'simultaneous(1,0)': 'FREQ 1 0',
                         'spike_backstep()': 'SPIK 900'}
            if proc.stdout.strip() != witnesses[call]:
                raise ValueError(proc.stdout)
        if expected:
            raise RuntimeError(f'mutation survived {call}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    top = parser.parse_args().top
    rtl, = re.findall(rf'^module {MODULE}\(.*?^endmodule', top.read_text(), re.M | re.S)
    # P+55 with poll 4 is the first idle cycle following FIN2.
    cases = [
        ('rollback', 'scenario(1,4,5,55)', 'rollback',
         "1'b0", 'unexpected pre-edge trim'),
        ('stale-commit', 'scenario(1,4,1,54)', 'commit',
         'in_fin2', 'freq_errors:'),
        ('lock', 'scenario(1,4,1,54)', 'o_synced',
         '(fs | small_spike) & ~x8', 'lock_errors:'),
        ('resume', 'scenario(1,4,5,1)', 'step_arrived',
         "1'b0", 'fresh sample refused'),
        ('nominal', 'scenario(1,4,0,0)', 'candidate',
         'freq', 'learned:'),
        ('simultaneous', 'idle_notice(0,1)', 'pending_leap',
         "1'b0", 'unqualified event in idle at 1'),
        ('integral', 'simultaneous(1,0)', 'ien',
         'muv & ~p_spkbig', 'passage between FREQ generations'),
        ('freq-count', 'simultaneous(1,0)', 'fc_n',
         "spk ? 3'b000 : fc_inc", 'passage between FREQ generations'),
        ('stepout', 'spike_backstep()', 'el_so',
         "(el >= 48'h3840000)", 'premature STEPOUT after a backstep'),
    ]
    for name, call, wire, replacement, reason in cases:
        run(rtl, call, None)
        pattern = rf'(^  assign {wire} = )([^;]+);'
        mutant, count = re.subn(pattern, lambda m: m[1]+replacement+';', rtl, flags=re.M)
        if count != 1 or mutant == rtl:
            raise ValueError(f'{count} assignments to {wire}')
        run(mutant, call, reason)
        print(name, 'detected')


if __name__ == '__main__':
    main()
