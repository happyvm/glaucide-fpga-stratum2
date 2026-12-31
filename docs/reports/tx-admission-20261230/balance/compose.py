#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Combine the local occupancy recurrences and check a conditional service bound."""
from pathlib import Path
import subprocess
import sys

lines = ['(set-logic QF_LIA)']
expected = []


def integer(name, limit):
    lines.extend([f'(declare-const {name} Int)', f'(assert (<= 0 {name} {limit}))'])
    return name


def claim(name, expr, result='unsat'):
    lines.extend(['(push)', f'(assert {expr})', '(check-sat)', '(pop)'])
    expected.append((name, result))


# All events count accepted transfers. Each transit edge occurs with
# opposite signs at its two incident stages. There is no source on h3.
before, after = [], []


def stage(name, capacity, inc, dec):
    before.append(integer(name, capacity))
    after.append(integer(name+'_next', capacity))
    lines.append(f'(assert (= {name}_next (- (+ {name} {inc}) {dec})))')


for f in [4, 6]:
    for event in ('reply', 'poll', 'control', 'q_pop', 'udp_in', 'udp_out',
                  'ip_grant', 'ip_out', 'eth_grant'):
        integer(event+str(f), 1)
    lines += [f'(assert (<= (+ q_pop{f} poll{f}) 1))',
              f'(assert (<= (+ control{f} ip_grant{f}) 1))']
    stage(f'q{f}', 2, f'reply{f}', f'q_pop{f}')
    stage(f'uq{f}', 2, f'(+ q_pop{f} poll{f})', f'udp_in{f}')
    stage(f'udp{f}', 1, f'udp_in{f}', f'udp_out{f}')
    stage(f'ut{f}', 2, f'udp_out{f}', f'ip_grant{f}')
    stage(f'a{f}', 2, f'(+ control{f} ip_grant{f})', f'ip_out{f}')
    stage(f'h{f}', 2, f'ip_out{f}', f'eth_grant{f}')
for event in ('arp', 'last_in', 'finish'):
    integer(event, 1)
lines += ['(assert (<= (+ eth_grant4 eth_grant6 arp) 1))',
          '(assert (<= (+ reply4 reply6) 1))']
stage('prefix_to_fcs', 4, '(+ arp eth_grant4 eth_grant6)', 'last_in')
stage('fcs', 1, 'last_in', 'finish')
lines += ['(assert (<= last_in prefix_to_fcs))',
          '(assert (<= finish (+ last_in fcs)))',
          '(define-fun old () Int (+ '+ ' '.join(before)+'))',
          '(define-fun new () Int (+ '+ ' '.join(after)+'))',
          '(define-fun granted () Int (+ arp control4 control6 poll4 poll6 reply4 reply6))']
claim('feasible', 'true', 'sat')
claim('capacity', '(or (> old 27) (> new 27))')
claim('no_empty_retirement', '(and (= old 0) (= finish 1))')
claim('conservation', '(not (= new (- (+ old granted) finish)))')
claim('simultaneous', '(and (= granted 5) (= finish 1) (= reply4 0) (= reply6 0))', 'sat')
claim('omit_arp', '(not (= new (- (+ old granted) finish arp)))', 'sat')
claim('omit_terminal', '(not (= new (+ old granted)))', 'sat')

# A separate conditional ranking lemma, expressed in units of four NET
# clocks per byte including the Ethernet overhead. Budget and cost are
# accounting units, not an assumption that all pipeline stalls are absent.
integer('previous_work', 27 * 1538 * 4)
integer('charged', 5 * 1538 * 4)
integer('retired', 32 * 1538 * 4)
lines += ['(define-fun remaining () Int (- (+ previous_work charged) retired))',
          '(assert (<= 0 remaining))']
for profile, cost in [('france', 4*(2*1538+114+84)), ('all_ports', 4*(2*1538+134+154+84))]:
    cond = f'(and (<= charged {cost}) (> retired {cost}))'
    claim(profile+'_service_feasible', cond, 'sat')
    claim(profile+'_decrease', f'(and {cond} (>= remaining previous_work))')
    claim(profile+'_equal_rate', f'(and (= charged {cost}) (= retired {cost}) '
          '(= remaining previous_work) (> remaining 0))', 'sat')

if __name__ == '__main__':
    data = '\n'.join(lines)+'\n'
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(data)
    run = subprocess.run(['z3', '-in'], input=data, text=True, capture_output=True, timeout=30, check=True)
    for (name, want), got in zip(expected, run.stdout.splitlines(), strict=True):
        if got != want:
            raise ValueError((name, got, want))
        print(name, got)
