#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Count only vectors that actually passed strict trace comparison."""
import csv
from collections import Counter
import re
from pathlib import Path
import sys

work = Path(sys.argv[1])
results, = (work/'cosim').glob('full.*/results.csv')
with results.open() as stream:
    cases = list(csv.DictReader(stream))
with (work/'rust.csv').open() as stream:
    expected = {r['suite']:int(r['passed']) for r in csv.DictReader(stream)}
suites = {'fcs':['eth_tx_native32','fcs32'], 'icmp6':['icmpv6','nd_client'],
          'selection':['selection']}[sys.argv[2]]
if (Counter(r['suite'] for r in cases) != {s:expected[s] for s in suites}
        or len({(r['suite'],r['test']) for r in cases}) != len(cases)):
    raise ValueError('incomplete suites')
writer = csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(['suite','test','result','benches','streaming_vectors'])
for r in sorted(cases, key=lambda x:(x['suite'], x['test'])):
    suite, test = r['suite'], r['test']
    folder = results.parent/suite/test.replace('::','__')
    logs = list(folder.rglob('replay.log'))
    count = int(r['benches'])
    status = 'COMPILE_ONLY' if test.startswith('lowers_') else 'PASS'
    if (r['result']!=status or r['details']!=status or len(logs)!=count
            or (count==0) != (status=='COMPILE_ONLY')):
        raise ValueError(r)
    vectors = 0
    for log in logs:
        if 'the lowering agrees with the trace' not in log.read_text():
            raise ValueError(log)
        match = re.search(r'(\d+) streaming vectors', (log.parent/'generator.log').read_text())
        if not match:
            raise ValueError(log)
        vectors += int(match[1])
    writer.writerow([suite,test,status,count,vectors])
