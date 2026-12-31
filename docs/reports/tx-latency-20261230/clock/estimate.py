#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare isolated generated modules with the repository's structural model."""
from collections import Counter
import csv
from pathlib import Path
import re
import sys
import tempfile

ROOT = next(p for p in Path(__file__).resolve().parents if (p / 'tools/estimate_timing.py').is_file())
sys.path.insert(0, str(ROOT))
from tools import estimate_timing as timing


def estimate(top, path):
    rtl = top.read_text()
    for name in ('lat', 'route', 'arb4', 'arb6', 'uarb4', 'uarb6', 'eth_tx_fcs'):
        block, = re.findall(rf'^module arty_top_core_{name}\(.*?^endmodule$', rtl, re.M | re.S)
        path.write_text(block + '\n')
        _, mod = timing.synth_json(str(path))
        cnt = Counter(c['type'] for c in mod['cells'].values())
        paths, _ = timing.analyse(mod)
        domains, ports, _ = timing.summarise(paths)
        reg_max = max((x['delay'] for paths in domains.values() for x in paths), default=0)
        port_max = max((x['delay'] for x in ports), default=0)
        yield [name, sum(cnt[f'LUT{i}'] for i in range(1, 7)),
               sum(v for k, v in cnt.items() if k.startswith('FD')),
               cnt['DSP48E1'], cnt['CARRY4'], round(reg_max, 2), round(port_max, 2)]


if __name__ == '__main__':
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('module lut ff dsp carry4 reg_model_ns port_model_ns'.split())
    with tempfile.TemporaryDirectory() as work:
        for row in estimate(Path(sys.argv[1]), Path(work)/'unit.v'):
            writer.writerow(row)
            sys.stdout.flush()
