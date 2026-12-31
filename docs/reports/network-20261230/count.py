#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile per-run RX credits and TX grants with the MII pins and scoreboards."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent


def read(name):
    with (HERE / name).open() as stream:
        return list(csv.DictReader(stream))


def runs():
    # Keep one row per stimulus, even when IPv6 is split into three batches
    # to keep the valid NTP responses below the per-prefix quota.
    table = defaultdict(list)
    for row in read('length/results.csv'):
        family = int(row['ip_version'])
        if int(row['index']) == 1 or (family == 6 and row['case'] in ('ip_tail_to_mtu', 'cut_1')):
            name = f"length/v{family}-{row['index']}.log"
        table[name].append(row['reply'] != 'none')
    for row in read('ip/results.csv'):
        assert row['expected_tx'] == row['observed_tx']
        assert row['expected_ip'] == row['observed_ip']
        table[f"ip/{row['batch']}.log"].append(row['observed_tx'] != 'silent')
    for row in read('mix/frames.csv'):
        assert row['result'] in ('reply', 'normal', 'RATE', 'leak')
        table[f"mix/run/{row['phase_ns']}/{row['case']}.log"].append(True)
    for path, answers in table.items():
        yield path.partition('/')[0], path, len(answers), sum(answers)
    for phase in (8, 21):
        for prefix in ('p', 'long'):
            group = 'integrity' if prefix == 'p' else 'burst'
            root = f'integrity/{prefix}{phase}'
            for row in read(root + '.csv'):
                assert int(row['phase_ns']) == phase
                assert int(row['rx']) == int(row['rejected']) + int(row['replies'])
                yield group, f"{root}/{row['case']}/run.log", int(row['rx']), int(row['replies'])


def check(lines, rx, replies):
    assert not any('FATAL' in s or 'ERROR:' in s for s in lines)
    assert any('$finish' in s for s in lines)
    assert sum(line.endswith(' rx_sfd') for line in lines if line.startswith('EV ')) == rx
    # Count distinct TX_EN intervals independently of the decoded contents.
    cycles = [int(s.split()[1]) for s in lines if s.startswith('TX ')]
    assert cycles and all(y > x for x, y in zip(cycles, cycles[1:]))
    assert sum(y != x+1 for x, y in zip(cycles, cycles[1:])) == replies
    idle, = [s.split()[1:] for s in lines if s.startswith('IDLE ')]
    assert [int(x, 16) for x in idle] == [16, 0, 0, 0, 0, 0, 0]
    counters, = [s.split()[1:] for s in lines if s.startswith('COUNT ')]
    debit, issue, credit, grants, ends, rewinds, commits, acks = map(int, counters)
    assert debit == rx == issue == credit
    assert grants == ends == rewinds + commits and rewinds >= 0
    assert commits == acks == replies + 1   # the initial ARP request
    return Counter(runs=1, rx=rx, replies=replies, silent=rx-replies, credits=credit,
                   grants=grants, rewinds=rewinds, commits=commits, acks=acks)


def main(root):
    if not __debug__:
        raise SystemExit('Python assertions required')
    rows = defaultdict(Counter)
    seen = set()
    for group, name, rx, replies in runs():
        assert name not in seen, name
        seen.add(name)
        try:
            rows[group].update(check((root/name).read_text().splitlines(), rx, replies))
        except Exception as exc:
            raise RuntimeError(f'{name} expected {rx} RX, {replies} replies') from exc
    assert {g: r['runs'] for g, r in rows.items()} == dict(length=4, ip=19, mix=10,
                                                            integrity=60, burst=2)
    rows['total'] = sum(rows.values(), Counter())
    out = csv.writer(sys.stdout, lineterminator='\n')
    fields = 'runs rx replies silent credits grants rewinds commits acks'.split()
    out.writerow(['group', *fields])
    for key, counts in rows.items():
        out.writerow([key, *(counts[field] for field in fields)])


if __name__ == '__main__':
    main(Path(sys.argv[1]))
