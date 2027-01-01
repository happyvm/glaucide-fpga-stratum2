#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Different idle data at the generated 38-bit channel input must be invisible."""
from pathlib import Path
import subprocess
import sys

CHECK = """
module check(input clk, rst, offer, take, input [37:0] data, idle, output ok);
    wire [37:0] a, b, ta, tb;
    wire va, vb, ra, rb, fa, fb;
    arty_top_txhdl_chan left(.clk(clk), .rst(rst), .tx_data(data), .tx_valid(offer),
        .tx_ready(ra), .rx_ready(take), .rx_valid(va), .rx_data(a), .tail(ta), .tail_v(fa));
    arty_top_txhdl_chan right(.clk(clk), .rst(rst), .tx_data(offer ? data : idle), .tx_valid(offer),
        .tx_ready(rb), .rx_ready(take), .rx_valid(vb), .rx_data(b), .tail(tb), .tail_v(fb));
    assign ok = (va == vb && ra == rb && a == b && fa == fb && (!fa || ta == tb));
endmodule
"""


def main(work, files):
    work.mkdir()
    bodies = {}
    for file in files:
        text = file.read_text()
        if (text.count('arty_top_txhdl_chan #(.W(38)) rp_chan(') != 1 or
                '.tx_data(rp_tx_data), .tx_valid(rp_tx_valid), .tx_ready(rp_tx_ready)' not in text or
                '.reply_data(rp_tx_data)' not in text or '.reply_valid(rp_tx_valid)' not in text):
            raise ValueError(f'check channel wiring: {file}')
        name = 'module arty_top_txhdl_chan #'
        body = name + text.split(name)[1].split('endmodule')[0] + 'endmodule\n'
        bodies.setdefault(body, []).append(file.parent.name)
    if not bodies:
        raise ValueError('no tops')
    for index, (body, profiles) in enumerate(bodies.items()):
        run = work/str(index)
        run.mkdir()
        (run/'fifo.v').write_text(body)
        (run/'check.v').write_text(CHECK)
        script = ('read_verilog fifo.v; chparam -set W 38 arty_top_txhdl_chan; proc; '
                  'expose arty_top_txhdl_chan/w:tail arty_top_txhdl_chan/w:tail_v; '
                  'read_verilog -noautowire check.v; hierarchy -check -top check; '
                  'flatten; opt; check -assert; sat -verify -tempinduct -maxsteps 3 -prove ok 1')
        with (run/'log').open('w') as stream:
            subprocess.run(['yosys','-Q','-p',script], cwd=run, check=True, stdout=stream, stderr=subprocess.STDOUT)
        print('PASS 38-bit channel', *profiles)


if __name__ == '__main__':
    main(Path(sys.argv[1]), list(map(Path,sys.argv[2:])))
