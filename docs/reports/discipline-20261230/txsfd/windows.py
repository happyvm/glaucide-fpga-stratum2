#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Group shifted classic replies by the first network observation of the step."""
from collections import defaultdict
import csv
from pathlib import Path
import sys

windows = ('before_commit', 'queued_before_preamble', 'during_preamble', 'after_sfd')
groups = defaultdict(list)
path = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).with_name('results.csv')
with path.open() as inputs:
    for row in csv.DictReader(inputs):
        if abs(int(row['t3_minus_sfd_q32'] or 0)) <= 1 << 31:
            continue
        t3, step, epoch, commit, sfd = (int(row[key + '_ns'])
                                       for key in ('t3', 'step', 'epoch_net', 'commit', 'sfd'))
        # First of 15 nibbles 0x5 before the final SFD nibble, at 25 MHz.
        launch = sfd - 15 * 40
        assert t3 < commit < launch and step < sfd and t3 < epoch
        groups[sum(edge <= epoch for edge in (commit, launch, sfd))].append(
            (row['scenario'], epoch - commit, epoch - launch, epoch - sfd))
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(['network_observation', 'cases', 'scenarios'] + [
    f'epoch_minus_{event}_{bound}_ns' for event in ('commit', 'preamble', 'sfd') for bound in ('min', 'max')
])
for index, name in enumerate(windows):
    samples = groups[index]
    kind, *delays = zip(*samples)
    writer.writerow([name, len(samples), ' '.join(sorted(set(kind)))] +
                    [n for values in delays for n in (min(values), max(values))])
