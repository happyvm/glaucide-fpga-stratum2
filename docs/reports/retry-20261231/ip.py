#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the IPv4/IPv6 service contract, including early abort and drain."""
from pathlib import Path
import re
import sys

from arbiter import run
from collect import once

HERE = Path(__file__).resolve().parent


def main(source, work):
    rtl = source.read_text()
    for family, words in [('4', 5), ('6', 10)]:
        unit = 'arty_top_core_ipv'+family+'_tx'
        module, = re.findall(r'^module '+unit+r'\(.*?(?=^endmodule$)', rtl, re.S | re.M)
        monitor = (HERE/'ip.svh').read_text().replace('HEADER_WORDS', str(words))
        model = '`undef FORMAL\n'+module+monitor
        for task in ('prove', 'cover'):
            run(work/family/task, unit, model, task)
        for name, old, new in [
            ('skip', 'if (send_h) begin', 'if (is_hdr) begin'),
            ('end', "payload_data[1] ? 2'b00 : 2'b11", "payload_data[1] ? 2'b11 : 2'b00"),
            ('wait', 'go | (is_drain & payload_valid)', 'go | (is_drain & payload_valid & out_ready)'),
            ('data', ' : payload_data[37:6]);', " : 32'd0);"),
        ]:
            run(work/family/name, unit, once(model, old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
