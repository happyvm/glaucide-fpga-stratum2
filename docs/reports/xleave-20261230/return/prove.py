#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract both actual 140-bit channels, crossing and target decoder from the split top."""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def one(pattern, text):
    item, = re.findall(pattern, text, re.S | re.M)
    return item


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('--mutations', action='store_true')
    args = parser.parse_args()
    source = args.top.read_text()
    modules = ['arty_top_txhdl_chan_event', 'arty_top_core_stamp_tx_cross', 'arty_top_core_stamp_input']
    code = [one(rf'^module {name}\b.*?^endmodule', source) for name in modules]
    core = one(r'^module arty_top_core\(.*?^endmodule', source)
    instances = []
    for name in ('st_chan', 'net_st_chan'):
        instances.append(one(rf'^  {modules[0]} #\(\.W\(140\)\) {name}\(.*?^  \);', core))
    for module, name in zip(modules[1:], ('stamp_tx_cross', 'stamp_input')):
        instances.append(one(rf'^  {module} {name}\(.*?^  \);', core))
    monitor = (HERE / 'monitor.v').read_text()
    code.append(monitor.replace('  // INSERT_INSTANCES', '\n'.join(instances)))
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        baseline = '\n'.join(code)
        cases = [('prove', 'abc pdr', 'induction', baseline), ('cover', 'smtbmc z3', 'three events', baseline)]
        if args.mutations:
            edits = [
                ('head', 'head <= tx_data;', "head <= tx_data ^ 140'd1;"),
                ('crossing', 'assign out_data = inp_data;', "assign out_data = inp_data ^ (140'd1 << 64);"),
                ('slot', 'input_data[138:128]', "(input_data[138:128] ^ 11'd1)"),
                ('role', 'assign client = (input_valid & input_data[139]);',
                 'assign client = (input_valid & ~input_data[139]);'),
            ]
            for name, old, new in edits:
                if baseline.count(old) != 1:
                    raise RuntimeError(f'unexpected number of {old} matches')
                cases.append(('bmc', 'smtbmc z3', name, baseline.replace(old, new)))
        for mode, engine, label, stage in cases:
            (root / 'stage.v').write_text(stage)
            (root / 'run.sby').write_text(f"""[options]
mode {mode}
multiclock on
depth 100
[engines]
{engine}
[script]
read_verilog -formal -DFORMAL stage.v
prep -top return_formal
[files]
stage.v
""")
            proc = subprocess.run(['sby', '-f', 'run.sby'], cwd=root, text=True,
                                  stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if mode == 'bmc':
                if proc.returncode != 2 or 'DONE (FAIL' not in proc.stdout or 'Assert failed' not in proc.stdout:
                    raise RuntimeError(proc.stdout[-2000:])
                print(label, 'detected', flush=True)
                continue
            if proc.returncode or 'DONE (PASS' not in proc.stdout:
                raise RuntimeError(proc.stdout[-2000:])
            print(mode, 'PASS', flush=True)
            for line in proc.stdout.splitlines():
                if 'reached cover statement' in line:
                    print('three events at step', line.split('step ')[-1], flush=True)


if __name__ == '__main__':
    main()
