#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolate SFD sampling, resolution and tagged completion from both RAMs."""
from pathlib import Path
import argparse
import re
import subprocess

HERE = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    args.work.mkdir(exist_ok=True, parents=True)
    name = 'arty_top_core_tx_path_store'
    module, = re.findall(rf'^module {name}\(.*?(?=^endmodule)', args.top.read_text(), re.M | re.S)
    code = '`undef FORMAL\n' + module + (HERE / 'monitor.svh').read_text()
    (args.work / 'stage.sv').write_text(code)
    for mode, engine in [('prove', 'abc pdr'), ('cover', 'smtbmc z3')]:
        (args.work / f'{mode}.sby').write_text(f"""[options]
mode {mode}
multiclock on
depth 86
[engines]
{engine}
[script]
read_verilog -formal -sv -noautowire stage.sv
hierarchy -top {name}
proc
delete -output w:*
setattr -unset init w:cookie_head
cutpoint w:have w:hlast w:cookie_head
opt_clean -purge
prep -top {name}
[files]
stage.sv
""")
        subprocess.run(['sby', '-f', f'{mode}.sby'], cwd=args.work, check=True)


if __name__ == '__main__':
    main()
