#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reconcile local replay reports with Rust sources, Cargo and bench evidence."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'docs/reports/inventory-20261230'))
from tools.cosim import replay
from inventory import LONG, cargo, inventory

FIELDS = ('suite', 'test', 'result', 'benches', 'details', 'inputs_sha256')
SUCCESS = 'the lowering agrees with the trace'


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit_bench(path):
    strict = (path/'replay.log').read_text(errors='replace')
    ports = [line.split() for line in (path/'dut.ports').read_text().splitlines()]
    require(ports and (path/'compile.log').is_file(), f'missing compilation or ports: {path}')
    retry = path/'transfer_replay.log'
    if SUCCESS in strict:
        require(not retry.exists() and ' differs at ' not in strict, f'contradictory replay: {path}')
        return 'PASS', ()
    differences = [line.split()[0] for line in strict.splitlines() if ' differs at ' in line]
    require(differences and SUCCESS in retry.read_text(errors='replace')
            and (path/'qualify.log').is_file() and (path/'transfer_compile.log').is_file(),
            f'no qualified comparison: {path}')
    for signal in set(differences):
        valid = signal.removesuffix('_ready') + '_valid'
        require(signal.endswith('_ready') and [signal, 'rxout', '1'] in ports
                and [valid, 'rxin', '1'] in ports, f'unpaired idle exception: {path} {signal}')
    return 'PASS_IDLE_READY', tuple(sorted(set(differences)))


def evidence(directory, row):
    suite, test, result, number, details = (row[k] for k in FIELDS[:-1])
    if result == 'IGNORED':
        require((suite, test) == LONG, 'unapproved ignored case')
        return Counter(), set()
    path = directory/suite/test.replace('::', '__')
    rust = (path/'rust.log').read_text(errors='replace')
    require(re.search(r'^test ' + re.escape(test) + r'(?: - should panic)? \.\.\. ok$', rust, re.M)
            and 'test result: ok. 1 passed; 0 failed; 0 ignored;' in rust, f'Rust: {path}')
    benches = list(path.glob('bench-*')) + list(path.glob('comb-*'))
    if (path/'replay.log').exists():
        benches.append(path)
    require(len(benches) == int(number), f'bench count: {path}')
    counts, exceptions = Counter(), set()
    for bench in benches:
        status, signals = audit_bench(bench)
        counts[status] += 1
        for signal in signals:
            exceptions.add((suite, test, str(bench.relative_to(path)), signal))
    for design in path.glob('compile-*'):
        require((design/'module.txt').read_text().strip() and (design/'compile.log').is_file(),
                f'no compile evidence: {design}')
        counts['COMPILE_ONLY'] += 1
    if result == 'HOST_ONLY':
        require(not counts, f'unexpected DUT: {path}')
    else:
        require(';'.join(sorted(counts)) == details, f'bench status: {path}')
    return counts, exceptions


def reconcile(reports, inputs, ignored):
    # Old fingerprints never contribute. Later attempts replace prior verdicts,
    # including a failure after a previous success.
    selected = {}
    for report in reports:
        passed = replay.previous_successes(report, inputs, ignored)
        with report.open(newline='') as stream:
            rows = csv.DictReader(stream)
            require(tuple(rows.fieldnames or ()) == FIELDS, f'columns: {report}')
            for row in rows:
                key = row['suite'], row['test']
                require(key in inputs, f'unknown case: {key}')
                if row['inputs_sha256'] == inputs[key]:
                    selected[key] = (report.parent, row, key in passed)
    missing = inputs.keys() - selected.keys()
    failed = [k for k, (_, _, ok) in selected.items() if not ok]
    require(not missing and not failed,
            f'{len(missing)} missing {sorted(missing)[:4]}, {len(failed)} failed {failed[:4]}')
    return {k: selected[k][:2] for k in sorted(inputs)}


def grouped(idle):
    """Keep contiguous bench ranges explicit without listing 512 identical rows."""
    groups = defaultdict(list)
    for suite, test, bench, signal in sorted(idle):
        groups[suite, test, signal].append(bench)
    for (suite, test, signal), benches in groups.items():
        first = previous = benches[0]
        for bench in benches[1:]:
            left = re.fullmatch(r'bench-(\d{4})', previous)
            right = re.fullmatch(r'bench-(\d{4})', bench)
            if not (left and right and int(left[1])+1 == int(right[1])):
                yield suite, test, signal, first, previous
                first = bench
            previous = bench
        yield suite, test, signal, first, previous


def verify(args):
    build = json.loads(args.inventory.read_text().splitlines()[-1])
    require(build.get('reason') == 'build-finished' and build.get('success') is True, 'incomplete build')
    tests = replay.inventory(args.inventory)
    inputs = replay.fingerprints(tests, args.fst2tb)
    ignored = {t[:2] for t in tests if t[3]}
    files = {p.relative_to(ROOT): p.read_text() for base in ('rtl/tests', 'rtl/src')
             for p in (ROOT/base).rglob('*.rs')}
    require(inputs and ignored == {LONG} and inputs.keys() == inventory(files).keys()
            == cargo(args.ordinary, args.long), 'inconsistent source/build/test inventory')
    selected = reconcile(args.reports, inputs, ignored)
    with (HERE/'host_tests.csv').open(newline='') as stream:
        host = [(r['suite'], r['test']) for r in csv.DictReader(stream)]
    require(sorted(host) == [k for k, (_, r) in selected.items() if r['result'] == 'HOST_ONLY'],
            'host-only inventory drift')
    counts, exceptions = Counter(), set()
    by_suite = defaultdict(Counter)
    modules = []
    for (suite, test), (directory, row) in selected.items():
        sizes, idle = evidence(directory, row)
        counts.update(sizes)
        exceptions.update(idle)
        by_suite[suite][row['result']] += 1
        by_suite[suite]['strict_benches'] += sizes['PASS']
        by_suite[suite]['idle_benches'] += sizes['PASS_IDLE_READY']
        by_suite[suite]['modules'] += sizes['COMPILE_ONLY']
        if sizes['COMPILE_ONLY']:
            path = directory/suite/test.replace('::', '__')
            for design in sorted(path.glob('compile-*')):
                modules.append((suite, test, design.name, (design/'module.txt').read_text().strip()))
    args.output.mkdir(parents=True, exist_ok=True)
    require(args.output.resolve() != HERE, 'keep review lists separate from generated results')
    for name, labels, rows in [
        ('idle.csv', 'suite test signal first last', grouped(exceptions)),
        ('compile.csv', 'suite test design module', modules),
    ]:
        path = args.output/name
        with path.open('w', newline='') as stream:
            writer = csv.writer(stream, lineterminator='\n')
            writer.writerow(labels.split())
            writer.writerows(rows)
        require(path.read_text() == (HERE/name).read_text(), f'review changes in {name}')
    with (args.output/'qualified.csv').open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS, lineterminator='\n')
        writer.writeheader()
        writer.writerows(row for _, row in selected.values())
    with (args.output/'suites.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        labels = 'PASS PASS_IDLE_READY COMPILE_ONLY HOST_ONLY IGNORED strict_benches idle_benches modules'.split()
        writer.writerow(['suite', *labels])
        for suite, totals in sorted(by_suite.items()):
            writer.writerow([suite, *(totals[name] for name in labels)])
    print('cases', len(inputs), sorted(Counter(r['result'] for _, r in selected.values()).items()))
    print('benches', sorted(counts.items()), 'idle signals per bench', len(exceptions))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('inventory', 'fst2tb', 'ordinary', 'long', 'output'):
        parser.add_argument('--'+name, type=Path, required=True)
    parser.add_argument('reports', nargs='+', type=Path, help='oldest first')
    verify(parser.parse_args())
