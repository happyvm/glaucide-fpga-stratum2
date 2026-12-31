#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Conditional poll drain budget, in nominal 50 MHz NET / 25 MHz TX service."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'tx-guard-20261230'/'bound'))
from bound import budget

# Replace the server-specific UDP prefix. The per-round costs already
# include serialization, FCS and the wait for completion of each frame.
step = budget(rounds=1, source_cycles=8192, network_cycles=16,
              frame_cycles=128, tx_ns=40)['round_ns']
deadline = (1 << 19) * 40  # discard one extra edge of guard
print('mode,net_prefix_cycles,rounds,round_ns,total_ns,margin_ns')
for mode, prefix in [('plain', 7), ('signed', 132)]:
    for count in (5, 8, 9):
        total = prefix * 20 + count * step
        margin = deadline - total
        if (margin > 0) != (count <= 8):
            raise ValueError('review service assumptions')
        print(f'{mode},{prefix},{count},{step},{total},{margin}')
