#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound residual service on the two queues, unpacker and actual MII transmitter."""
from pathlib import Path
import re
import sys
from store import HERE, once, run


def model(top):
    rtl = top.read_text()

    def unit(name):
        text, = re.findall(r'^module '+name+r'\b.*?^endmodule$', rtl, re.M | re.S)
        return text
    channel = unit('arty_top_txhdl_chan')
    channel = once(channel,'input rx_ready','input rx_ready, output [W-1:0] second, output second_v')
    channel = once(channel,'endmodule','assign second=tail; assign second_v=tail_v;\nendmodule')
    unpack = unit('arty_top_core_tx_path_unpack')
    unpack = once(unpack,'input out_ready','input out_ready, output [2:0] left, output final_w, output drop')
    unpack = once(unpack,'endmodule','assign left=n; assign final_w=last; assign drop=err;\nendmodule')
    mac = unit('arty_top_mii_tx')
    mac = once(mac,'output underrun','''output underrun, output [2:0] stage,
    output [4:0] count, output [10:0] length, output final_b, output fault''')
    mac = once(mac,'endmodule','''assign stage=state; assign count=cnt; assign length=len;
assign final_b=last; assign fault=err;
endmodule''')
    return '\n'.join(['`undef FORMAL', channel, unpack, mac, (HERE/'drain.svh').read_text()])


def main(top, work):
    text = model(top)
    run(work/'prove', text, depth=5, unit='drain')
    run(work/"ethernet", text, depth=5, unit="drain", defines="-DETHERNET")
    run(work/"cover", text, "cover", 56, covers=4, unit="drain")

    for name, old, new in [
        ('sfd', 'assign sfd = (1 ? pre_sfd : o_sfd);', 'assign sfd = o_sfd;'),
        ('fetch', '!open ? 18 : 0', '!open ? 17 : 0'),
        ('unpack', "assign final_byte = (n == 3'h1);", "assign final_byte = (n == 3'h2);"),
        ('spurious_underrun', 'if (ended) begin', 'if (ended) begin\n        und <= 1;'),
    ]:
        run(work/name, once(text, old, new), 'bmc', 60, True, defines='-DFAULT', unit='drain')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
