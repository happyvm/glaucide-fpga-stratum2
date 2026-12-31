#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Time the irreversible Ethernet grant against the release of reserve."""
from pathlib import Path
import csv
import subprocess
import sys

HERE = Path(__file__).resolve().parent
TRACE = '''
  always @(posedge clk_net) if (!rst_net) begin
    if (route.take) $display("DEADLINE grant %0d", $time);
    if (route.hold == 1) $display("DEADLINE limit %0d", $time);
    if (tx_arb.take_h) $display("DEADLINE header %0d", $time);
    if (finished) $display("DEADLINE tail %0d", $time);
  end
'''


def main():
    top, work = map(lambda x: Path(x).resolve(), sys.argv[1:])
    work.mkdir(parents=True, exist_ok=True)
    observed = work/'watch.v'
    subprocess.run([sys.executable, HERE/'observe.py', top, observed], check=True)
    text = observed.read_text()
    offset = text.index('endmodule', text.index('module arty_top_core('))
    observed.write_text(text[:offset] + TRACE + text[offset:])
    bench = HERE.parents[1]/'tx-expiry-20261230/queue'
    with (work/'rows.csv').open('w') as stream:
        subprocess.run([sys.executable, bench/'backlog.py', observed, work, '--thresholds', '0',
                        '--holds', '425000', '550000'], check=True, stdout=stream)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('hold_ns request profile grant_ns header_ns limit_ns fcs_ns reserve_slack_net'.split())
    with (work/'rows.csv').open() as stream:
        for row in csv.DictReader(stream):
            hold = row['hold_ns']
            lines = (work/'0'/f'00-{hold}.log').read_text().splitlines()
            events = [line.split()[1:] for line in lines if line.startswith('DEADLINE ')]
            grants = {int(t) for name, t in events if name == 'grant'}
            headers = [int(t) for name,t in events if name == 'header']
            tails = [int(t) for name,t in events if name == 'tail']
            assert len(grants) == 5 and len(headers) == len(tails) == 9
            grant = int(row['grant_ns'])
            tail = int(row['fcs_ns'])
            header = headers[tails.index(tail)]
            assert grant in grants and grant < header < tail
            assert not any(grant < t < tail for t in tails)
            limit = grant+352*20
            assert (['limit',str(limit)] in events) == (tail >= limit)
            writer.writerow([hold, row['request'], row['profile'], grant, header, limit,
                             tail, (limit-header)//20])


if __name__ == '__main__':
    main()
