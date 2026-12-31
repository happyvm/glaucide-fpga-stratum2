#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check historical coverage and compare matched NTP transactions."""
import argparse
import csv
from pathlib import Path
import sys

import run


def read(path):
    with path.open() as stream:
        return list(csv.DictReader(stream))


def historical():
    for suite, name in [('authpoll', 'results'), ('authpoll', 'results6'),
                        ('authfollow', 'results'), ('authfollow', 'shifted')]:
        yield from read(run.OLD/suite/(name+'.csv'))


def prediction(row):
    # Units of 2**-32 s. The network clock is 50 MHz. TxSchedule adds
    # only residual queue occupancy, rounded at scale 128.
    work = (170 if row['mode'][0] == 's' else 40) + 5*(row['mode'][1] == '6')
    wait = max(0, int(row['queued'])-work)
    edge = int(row['offer_grant'])-int(row['grant_vs_meta'])+int(row['meta_predict'])
    scale = round(128*(1 << 32)/50_000_000)
    return edge*(1 << 32)/50_000_000 + ((wait*scale+64) >> 7)


def validate(before, after):
    """Match both inputs and the old final reply per run, including pin times."""
    trials = list(run.cases())
    assert len({c.name for c in trials}) == len(trials) == 100
    assert len(before) == len(after) == 140
    it = iter(zip(before, after, strict=True))
    for case, old in zip(trials, historical(), strict=True):
        for j, mode in enumerate((case.first, case.second) if case.second else (case.first,), 1):
            a, b = next(it)
            assert a['case'] == b['case'] == case.name
            assert a['mode'] == b['mode'] == mode and a['reply'] == b['reply'] == str(j)
            # The time origin and request mode match. The fixed term
            # cancels, leaving at most one unit from accumulator truncation.
            delta = int(b['t3_hex'], 16)-int(a['t3_hex'], 16)
            assert abs(delta - (prediction(b)-prediction(a))) < 1
            for k in ('offer_ns', 'rx_sfd_ns', 't2_pin_ns', 'phase', 'echo', 'scenario', 'extra_nibbles', 'upstream'):
                assert a[k] == b[k], (case.name, j, k)
        assert a['latency_ns'] == old['latency_ns']
        if case.second:
            assert a['t3_pin_ns'] == old['second_pin_ns'] and a['fcs_margin'] == old['after_poll_fcs_cycles']
            assert a['ahead'] == old['delay_cycles'] and -int(a['grant_vs_meta']) == int(old['meta_cycle'])
            assert int(old['meta_cycle']) - int(a['decision_meta']) == int(old['decision_cycle'])
            assert int(old['meta_cycle']) + int(a['meta_predict']) == int(old['prediction_cycle'])
        else:
            assert a['t3_pin_ns'] == old['t3_pin_ns'] and a['queued'] == old['queued_cycles']
            assert int(old['poll_sfd_minus_rx_ns']) == int(a['offer_ns']) + int(a['offer_sfd_ns']) - int(a['rx_sfd_ns'])
            assert int(old['poll_grant_minus_t3_ns']) == 20*(int(a['grant_vs_meta']) - int(a['meta_predict']) - 1)
            assert int(old['server_grant_minus_t3_ns']) == 20*(int(a['meta_grant_reply']) - int(a['meta_predict']) - 1)
    assert next(it, None) is None


def summary(pairs):
    # The second row in a follow case describes the same upstream packet.
    polls = [(a, b) for a, b in pairs if a['reply'] == '1']
    output = dict(polls=len(polls), replies=len(pairs))
    for name, items, key in [('grant', polls, 'offer_grant'), ('poll_sfd', polls, 'offer_sfd_ns'),
                             ('poll_confirm', polls, 'offer_confirm_ns'), ('t1', polls, 'ram_t1_hex'),
                             ('order', pairs, 'poll_first'), ('reply_sfd', pairs, 'latency_ns'),
                             ('t3', pairs, 't3_hex')]:
        output[name+'_changed'] = sum(a[key] != b[key] for a, b in items)
    for name, items, key in [('grant', polls, 'offer_grant'), ('poll_ns', polls, 'offer_sfd_ns'),
                             ('reply_ns', pairs, 'latency_ns'), ('t3_pin_ns', pairs, 't3_pin_ns')]:
        diffs = [round(float(b[key])-float(a[key]), 3) for a, b in items]
        output[name+'_delta_min'] = min(diffs)
        output[name+'_delta_max'] = max(diffs)
    for i, prefix in enumerate(('v6_', 'v7_')):
        output[prefix+'over192'] = sum(int(p[i]['poll_fcs']) > 192 for p in polls)
        output[prefix+'prior'] = sum(int(p[i]['poll_first']) for p in pairs)
        for key in ('offer_grant', 'poll_fcs', 'offer_sfd_ns', 'offer_confirm_ns', 't1_pin_ns',
                    'decision_meta', 'meta_grant_reply', 'reserve', 'drain', 'hold', 'release_vs_fcs',
                    'fcs_margin', 'latency_ns', 't3_confirm_ns', 't3_pin_ns'):
            mapper = float if key in ('t1_pin_ns', 't3_confirm_ns', 't3_pin_ns') else int
            values = [mapper(p[i][key]) for p in pairs if p[i][key] != '']
            output[prefix+key+'_min'] = min(values)
            output[prefix+key+'_max'] = max(values)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before', type=Path)
    parser.add_argument('after', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('enable Python assertions')
    a, b = read(args.before), read(args.after)
    validate(a, b)
    pairs = list(zip(a, b, strict=True))
    groups = {'all': pairs, 'authpoll4': [], 'authpoll6': [], 'authfollow': []}
    for p in pairs:
        r = p[0]
        groups['authfollow' if r['scenario'] == 'follow' else 'authpoll'+r['upstream']].append(p)
    reports = [summary(data) for data in groups.values()]
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['metric', *groups])
    for key in reports[0]:
        writer.writerow([key, *(r[key] for r in reports)])


if __name__ == '__main__':
    main()
