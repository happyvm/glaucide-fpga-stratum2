#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A simultaneous offer starts the poll first, then the reply after FCS."""
from pathlib import Path
import sys

driver = Path(sys.argv[1])
watch = driver.with_suffix('.svh')
marker = '    if (dut.core.uarb4.t1) $display("COL POLL'
data = watch.read_text()
assert data.count(marker) == 1
watch.write_text(data.replace(marker, '''    if (dut.core.route.want && dut.core.uarb4.t1)
      $display("SIMULTANEOUS %0d", $time);
''' + marker))
old = "assert meta == poll, ('missed simultaneous grant', meta, poll)"
new = """offer, = (line.split()[1] for line in lines if line.startswith('SIMULTANEOUS '))
                    assert offer == poll
                    ending, = (int(line.split()[2]) for line in lines
                               if line.startswith('COL BODY ') and int(poll) < int(line.split()[2]) < int(meta))
                    assert int(meta) == ending + 20"""
data = driver.read_text()
assert data.count(old) == 1
driver.write_text(data.replace(old, new))
