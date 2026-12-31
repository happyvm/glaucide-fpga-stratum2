#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check simultaneous offers, followed by delayed acceptance in the trial."""
from pathlib import Path
import sys
from backlog import replace_one

driver, rtl, output = map(Path, sys.argv[1:])
# Original collision.py requires simultaneous admission, incompatible with
# the trial policy. Keep every packet and timing check and verify ordering.
old = "assert meta == poll, ('missed simultaneous grant', meta, poll)"
new = """offer, = (line.split()[1] for line in lines if line.startswith('SIMULTANEOUS '))
                    assert offer == poll
                    ending, = (int(line.split()[2]) for line in lines
                               if line.startswith('COL BODY ') and int(poll) < int(line.split()[2]) < int(meta))
                    assert int(meta) == ending + 20"""
driver.write_text(replace_one(driver.read_text(), old, new))
marker = '  reg [7:0] pending = 0;'
output.write_text(replace_one(rtl.read_text(), marker, marker + '''
  always @(posedge clk_net)
    if (!rst_net && is_idle && meta_valid && room && (arty_channels_tb.dut.core.uarb4.t1 || arty_channels_tb.dut.core.uarb6.t1))
      $display("SIMULTANEOUS %0d", $time);
'''))
