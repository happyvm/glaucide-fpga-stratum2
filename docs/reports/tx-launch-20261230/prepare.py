#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reuse earlier traffic drivers with pin markers and the launch capture rule."""
from pathlib import Path
import shutil
import sys

reports = Path(__file__).resolve().parents[1]
root = Path(sys.argv[1]).resolve()
root.mkdir(parents=True, exist_ok=False)
(root / 'tools').symlink_to(reports.parents[1] / 'tools', target_is_directory=True)
base = root / 'docs/reports'
base.mkdir(parents=True)
for suite in ('audit-20261230', 'tx-wait-20261222', 'xleave-20261230',
              'tx-latency-20261230', 'rust-review-20261222'):
    shutil.copytree(reports / suite, base / suite, ignore=shutil.ignore_patterns('__pycache__'))


def replace(file, old, new, n=1):
    path = base / file
    text = path.read_text()
    if text.count(old) != n:
        raise ValueError(f'{path} no longer matches {old!r}')
    path.write_text(text.replace(old, new))


# The store enable is combinational. The registered marker, tx_en and txd
# still identify the actual pin time, independently of that enable.
for script, count in [('tx-wait-20261222/watch.sv', 1),
                      ('xleave-20261230/watch.sv', 2),
                      ('rust-review-20261222/leap.sv', 1)]:
    replace(script, 'dut.tsfd', 'dut.mii_tx.o_sfd', count)
replace('xleave-20261230/replay.py',
        "TB.parents[3] / 'docs/reports/rust-review-20261222/leap.sv'",
        "HERE.parent / 'rust-review-20261222/leap.sv'")
replace('xleave-20261230/score.py', 'take == sfd + 40', 'take == sfd')
replace('xleave-20261230/score.py', '(acc - 258)', '(acc - 86)')
replace('tx-latency-20261230/mix/drift.py', 'take == sfd+period', 'take == sfd')
replace('tx-latency-20261230/mix/drift.py', 'stamp == now-258', 'stamp == now-86')

# The leap guard replay uses the same scoreboard through its older snapshot.
for suite in ('clock-step-20261230', 'discipline-20261230', 'tx-guard-20261230'):
    shutil.copytree(reports / suite, base / suite, ignore=shutil.ignore_patterns('__pycache__'))
replace('discipline-20261230/txsfd/sweep.py',
        "REPORTS = TB.parents[3] / 'docs/reports'", "REPORTS = HERE.parents[1]")
replace('discipline-20261230/txsfd/tx.sv', 'dut.tsfd', 'dut.mii_tx.o_sfd')
