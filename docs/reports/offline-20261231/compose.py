#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Board barrier, commit, TX Johnson counter and NET latency in one model."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'local-20261231'))
from restart import build, once, verify


def main(top, work):
    model, config = build(top)
    text = top.read_text()
    i = text.index('module arty_top_core_lat(')
    lat = text[i:text.index('endmodule', i)+len('endmodule')]
    lat = once(lat, '  input rst_tx,', '  output phase, tick,\n  input rst_tx,')
    model = once(model, '  input rx,', '  input rx, net,')
    model = once(model, '.clk_net(clk)', '.clk_net(net), .rst_net(net_reset)')
    model = once(model, 'wire hold;', 'wire hold, net_reset;')
    # Only the witnesses and negative controls use a clock schedule.
    # One global step is 5 ns. A lost lock interrupts an outstanding commit.
    model = once(model, '`ifdef REACH', (HERE/'compose.svh').read_text() + '\n`ifdef REACH')
    for old, new in [
        ('assume(rx == f_tick[1]);', 'assume(rx == f_tick[2]);\n    assume(net == f_tick[1]);'),
        ('f_tick != 376', 'f_tick != 400'),
        ('f_tick[1] && (f_tick < 368 || f_tick >= 724)', 'f_tick[2] && (f_tick < 392 || f_tick >= 748)'),
        ('f_tick < 368 ?', 'f_tick < 392 ?'),
        ('f_tick == 366', 'f_tick == 386'),
        ('f_tick == 710', 'f_tick == 738'),
        ('if (f_tick == 778)', 'if (f_tick == 848) cover(f_lost && seen_sys && seen_net && cpt == 11\'h456);\n    if (f_tick == 848)'),
    ]:
        model = once(model, old, new)
    config = config.replace('depth 780', 'depth 850')
    model += '\n' + lat + '\n'
    verify(work, model, config, 4, [
        ('sample', 'stable <= sample;', 'stable <= phase;'),
        ('lost', 'phase2 <= phase1;', 'phase2 <= phase2;'),
        ('restart', 'phase3 <= 0;', "phase3 <= 2'b01;"),
    ])


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
