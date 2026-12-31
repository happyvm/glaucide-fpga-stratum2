# SPDX-License-Identifier: Apache-2.0
import csv
from pathlib import Path
import tempfile
import unittest

from tools.cosim.qualify import FIELDS, SUCCESS, audit_bench, evidence, grouped, reconcile


class Qualification(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.bench = self.root/'suite'/'test'/'bench-0000'
        self.bench.mkdir(parents=True)
        self.key = 'suite', 'test'
        self.inputs = {self.key: 'hash'}
        (self.bench.parent/'rust.log').write_text(
            'test test ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored;\n')
        (self.bench/'dut.ports').write_text('b_ready rxout 1\nb_valid rxin 1\n')
        (self.bench/'compile.log').touch()
        (self.bench/'replay.log').write_text(SUCCESS)
        self.row = dict(zip(FIELDS, ['suite', 'test', 'PASS', '1', 'PASS', 'hash']))

    def report(self, name, **updates):
        path = self.root/name
        with path.open('w', newline='') as stream:
            writer = csv.DictWriter(stream, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerow(dict(self.row, **updates))
        return path

    def test_latest_attempt_wins(self):
        ok = self.report('ok')
        fail = self.report('fail', result='REPLAY_FAIL')
        stale = self.report('old', result='PASS', inputs_sha256='different')
        with self.assertRaises(ValueError):
            reconcile([ok, fail, stale], self.inputs, set())
        self.assertIn(self.key, reconcile([fail, ok], self.inputs, set()))

    def test_missing_or_unexpected(self):
        for inputs in ({**self.inputs, ('x', 'y'): 'hash'}, {('x', 'y'): 'hash'}):
            with self.assertRaises(ValueError):
                reconcile([self.report('ok')], inputs, set())

    def test_bench_count_and_kind(self):
        self.assertEqual(evidence(self.root, self.row)[0], {'PASS': 1})
        for change in (dict(benches='2'), dict(details='COMPILE_ONLY;PASS'), dict(result='HOST_ONLY')):
            with self.assertRaises(ValueError):
                evidence(self.root, dict(self.row, **change))

    def test_wrong_test(self):
        (self.bench.parent/'rust.log').write_text('test other ... ok\ntest result: ok. 1 passed; 0 failed; 0 ignored;')
        with self.assertRaises(ValueError):
            evidence(self.root, self.row)

    def test_idle_ranges_preserve_gaps(self):
        rows = {(*self.key, f'bench-{n:04d}', 'a_ready') for n in (0, 1, 3)}
        self.assertEqual(list(grouped(rows)), [
            (*self.key, 'a_ready', 'bench-0000', 'bench-0001'),
            (*self.key, 'a_ready', 'bench-0003', 'bench-0003')])

    def test_idle_only(self):
        for log in ('qualify.log', 'transfer_compile.log'):
            (self.bench/log).touch()
        retry = self.bench/'transfer_replay.log'
        retry.write_text(SUCCESS)
        strict = self.bench/'replay.log'
        for signal in ('b_valid', 'b_data', 'other_ready'):
            strict.write_text(signal + ' differs at tick 9')
            with self.assertRaises(ValueError):
                audit_bench(self.bench)
        strict.write_text('b_ready differs at tick 2')
        self.assertEqual(audit_bench(self.bench), ('PASS_IDLE_READY', ('b_ready',)))
        retry.write_text('failed')
        with self.assertRaises(ValueError):
            audit_bench(self.bench)

    def test_summary_from_complete_inventory(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from tools.cosim import qualify
        import contextlib
        import io

        review = self.root/'review'
        review.mkdir()
        (review/'host_tests.csv').write_text('suite,test,reason\n')
        (review/'idle.csv').write_text('suite,test,signal,first,last\n')
        (review/'compile.csv').write_text('suite,test,design,module\n')
        build = self.root/'build'
        build.write_text('{"reason":"build-finished","success":true}\n')
        args = SimpleNamespace(inventory=build, ordinary=None, long=None,
                               fst2tb=None, reports=[self.report('all')], output=self.root/'out')
        tests = [('suite', 'test', 'exe', False), (*qualify.LONG, 'clock', True)]
        inputs = {self.key: 'hash', qualify.LONG: 'other'}
        with args.reports[0].open('a', newline='') as stream:
            csv.writer(stream).writerow([*qualify.LONG, 'IGNORED', 0, '', 'other'])
        with (patch.object(qualify, 'ROOT', self.root), patch.object(qualify, 'HERE', review),
              patch.object(qualify.replay, 'inventory', return_value=tests),
              patch.object(qualify.replay, 'fingerprints', return_value=inputs),
              patch.object(qualify, 'inventory', return_value=inputs),
              patch.object(qualify, 'cargo', return_value=inputs.keys()),
              contextlib.redirect_stdout(io.StringIO())):
            qualify.verify(args)
            with (args.output/'suites.csv').open() as stream:
                rows = {r['suite']: r for r in csv.DictReader(stream)}
            self.assertEqual(rows['suite']['strict_benches'], '1')
            self.assertEqual(rows['clock_disc']['IGNORED'], '1')
            (review/'idle.csv').write_text('unexpected change\n')
            with self.assertRaisesRegex(ValueError, 'review changes in idle.csv'):
                qualify.verify(args)
