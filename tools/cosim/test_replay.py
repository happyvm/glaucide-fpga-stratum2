# SPDX-License-Identifier: Apache-2.0
"""Local resume and idle-ready regression tests. Run with python3 -m unittest tools.cosim.test_replay."""
import csv
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tools.cosim import replay


class Resume(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.exe = Path(tmp.name)/'test'
        self.exe.write_bytes(b'v1')
        self.path = Path(tmp.name)/'results.csv'
        self.key = ('unit', 'test')
        self.inputs = {self.key: 'old'}

    def write(self, *rows):
        with self.path.open('w', newline='') as stream:
            writer = csv.writer(stream)
            writer.writerow(('suite', 'test', 'result', 'benches', 'details', 'inputs_sha256'))
            for row in rows:
                writer.writerow((*self.key, *row))

    def test_binary_and_skip_change(self):
        def signature(skip):
            return replay.fingerprints([(*self.key, self.exe, skip)], sys.executable)
        first = signature(False)
        self.assertEqual(first, signature(False))
        self.assertNotEqual(first, signature(True))
        self.exe.write_bytes(b'v2')
        self.assertNotEqual(first, signature(False))

    def test_successes(self):
        for result, n in [('PASS', 1), ('PASS_IDLE_READY', 2), ('COMPILE_ONLY', 0)]:
            self.write((result, n, result, 'old'))
            self.assertEqual(replay.previous_successes(self.path, self.inputs, set()), {self.key})

    def test_partial_or_inconsistent(self):
        for row in [('PASS', 0, 'PASS', 'old'), ('PASS', 1, 'PASS', 'other'),
                    ('PASS', 1, 'PASS_IDLE_READY', 'old'), ('PASS', 1, 'PASS;MISMATCH', 'old'),
                    ('HOST_ONLY', 0, 'unknown', 'old'), ('COMPILE_ONLY', 1, 'COMPILE_ONLY', 'old'),
                    ('PASS', 1), ('IGNORED', 0, '', 'old'), ('REPLAY_FAIL', 1, 'PASS', 'old')]:
            with self.subTest(row=row):
                self.write(row)
                self.assertFalse(replay.previous_successes(self.path, self.inputs, set()))

    def test_ignore_requires_current_skip(self):
        self.write(('IGNORED', 0, '', 'old'))
        self.assertEqual(replay.previous_successes(self.path, self.inputs, {self.key}), {self.key})

    def test_conflicting_rows(self):
        self.write(('PASS', 1, 'PASS', 'old'), ('ERROR', 0, 'error', 'old'))
        with self.assertRaises(ValueError):
            replay.previous_successes(self.path, self.inputs, set())

    def test_legacy_csv(self):
        self.path.write_text('suite,test,result,benches,details\nunit,test,PASS,1,PASS\n')
        self.assertFalse(replay.previous_successes(self.path, self.inputs, set()))


class Qualification(unittest.TestCase):
    def test_only_known_idle_is_exempt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/'dut.ports').write_text('req_ready rxout 1\nreq_valid rxin 1\n')
            (root/'tb.v').write_text("""
module test;
reg req_valid, req_ready;
integer n;
initial begin
  req_ready=0;
  for (n=0;n<4;n=n+1) begin
    case (n)
      0: req_valid=0;
      1: req_valid=1;
      2: req_valid=1'bx;
      3: req_valid=1'bz;
    endcase
    if (1'b1 && req_ready !== 1'b1) $display("%0d",n);
  end
end
endmodule
""")
            subprocess.run([sys.executable, Path(__file__).with_name('qualify_ready.py').resolve(),
                            'dut.ports', 'tb.v', 'transfer.v'], cwd=root, check=True)
            subprocess.run(['iverilog', '-g2012', '-o', 'sim', 'transfer.v'], cwd=root, check=True)
            self.assertEqual(subprocess.check_output(['vvp', 'sim'], cwd=root, text=True).split(),
                             ['1', '2', '3'])


if __name__ == '__main__':
    unittest.main()
