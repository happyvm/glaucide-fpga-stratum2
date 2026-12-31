#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Keep the three generated instances and the production wire connections."""
from pathlib import Path
import re
import subprocess
import sys


def one(pattern, text):
    item, = re.findall(pattern, text, re.S | re.M)
    return item


def main():
    source = Path(sys.argv[1]).read_text()
    folder = Path(sys.argv[2])
    folder.mkdir(parents=True, exist_ok=True)
    name = 'arty_top_core_sync_engine'
    engine = one(rf'^module {name}\(.*?^endmodule', source)
    modules, instances = [], []
    for kind, inst in [('arty_top_txhdl_chan', 'leaps_chan'),
                       (name + '_servo', 'servo'), (name + '_leap_apply', 'leap_apply')]:
        code = one(rf'^module {kind}\b.*?^endmodule', source)
        # The full set of servo properties is proved separately by tagged.sh.
        if inst == 'servo':
            code = '`undef FORMAL\n' + code + '\n`define FORMAL'
        modules.append(code)
        instances.append(one(rf'^  {kind} [^\n]*\b{inst}\(.*?^  \);', engine))
    monitor = Path(__file__).with_name('notice.v').read_text()
    modules.append(monitor.replace('  // INSERT_INSTANCES', '\n'.join(instances)))
    (folder / 'notice.sv').write_text('\n'.join(modules))
    for mode, engine in [('prove', 'abc pdr'), ('cover', 'smtbmc z3')]:
        (folder / f'{mode}.sby').write_text(f"""[options]
mode {mode}
depth 12
[engines]
{engine}
[script]
read_verilog -formal -DFORMAL -noautowire -sv notice.sv
prep -top notice_formal
[files]
notice.sv
""")
        subprocess.run(['sby', '-f', f'{mode}.sby'], cwd=folder, check=True)


if __name__ == '__main__':
    main()
