#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound the service consumed by header insertion, clipping, padding and FCS."""
from pathlib import Path
import re
import sys

from store import once, run

HERE = Path(__file__).resolve().parent


FAULTS = {
    'prefix': [
        ('carry', 'carry <= pay_data[21:6];', 'carry <= pay_data[37:22];'),
        ('early', "count == 2'h2", "count == 2'h1"),
    ],
    'bound': [
        ('length', "16'h5ea);", "16'h5fe);"),
        ('drain', 'drain | out_ready', 'out_ready'),
    ],
    'fcs': [
        ('short', "16'h4) == 16'h3c", "16'h4) == 16'h38"),
        ('advance', 'if (padding) begin', 'if (st == 1) begin'),
        ('abort', 'assign finished = ((fcs | tail1) | abort);', 'assign finished = (fcs | tail1);'),
    ],
}


def main(top, work):
    text = top.read_text()
    for stage, covers, depth in [('prefix', 4, 12), ('bound', 3, 384), ('fcs', 6, 24)]:
        unit = 'arty_top_core_eth_tx_'+stage
        rtl, = re.findall(r'^module '+unit+r'\(.*?(?=^endmodule$)', text, re.S | re.M)
        model = rtl+(HERE/(stage+'.svh')).read_text()
        run(work/(stage+'_prove'), model, depth=3, unit=unit)
        run(work/(stage+'_cover'), model, 'cover', depth, covers=covers, defines='-DWITNESSES', unit=unit)
        for label, src, dst in FAULTS[stage]:
            run(work/(stage+'_'+label), once(model, src, dst), 'bmc', depth, True,
                defines='-DWITNESSES' if stage == 'bound' else '', unit=unit)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
