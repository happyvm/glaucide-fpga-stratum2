#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inventory and replay Rust integration-test benches individually."""
import argparse
import concurrent.futures
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[2]


def command(args, cwd, log, timeout, env=None):
    with log.open('wb') as stream:
        try:
            return subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                                  env=env, timeout=timeout).returncode == 0
        except subprocess.TimeoutExpired:
            stream.write(b'\nTIMEOUT\n')
            return False


def inventory():
    result = subprocess.run(['cargo', 'test', '--locked', '-p', 'ntp_fpga', '--no-run',
                             '--message-format=json'], cwd=ROOT, stdout=subprocess.PIPE,
                            text=True, check=True)
    tests = []
    for line in result.stdout.splitlines():
        item = json.loads(line)
        target = item.get('target', {})
        if item.get('reason') != 'compiler-artifact' or not item.get('profile', {}).get('test') or not item.get('executable'):
            continue
        executable = item['executable']
        suite = target['name']
        names = subprocess.check_output([executable, '--list', '--format', 'terse'], text=True)
        ignored = subprocess.check_output([executable, '--ignored', '--list', '--format', 'terse'], text=True)
        skipped = {line.removesuffix(': test') for line in ignored.splitlines() if line.endswith(': test')}
        tests.extend((suite, line.removesuffix(': test'), executable, line.removesuffix(': test') in skipped)
                     for line in names.splitlines() if line.endswith(': test'))
    return sorted(tests)


def replay_bench(bench, fst2tb, timeout, keep):
    tb = bench / 'tb.v'
    trace = bench / 'trace.vcd'
    # fst2tb expands every signal into a value per tick. Large simulations
    # can exhaust RAM before producing a testbench. Use bounded-memory replay
    # for long traces and cap the converter on shorter ones.
    if trace.exists() and trace.stat().st_size >= 8 * 1024 * 1024:
        generated = command([sys.executable, str(ROOT / 'tools/cosim/stream_replay.py'), '.'],
                            bench, bench / 'generator.log', timeout)
    else:
        trace_name = 'trace.vcd' if trace.exists() else 'trace.fst'
        convert = [fst2tb, trace_name, 'dut.ports', 'dut', 'dut', '--verilog', 'vectors.hex', 'vectors.hex']
        if shutil.which('prlimit'):
            convert = ['prlimit', '--as=4294967296', '--', *convert]
        with tb.open('wb') as stream, (bench / 'generator.log').open('wb') as errors:
            try:
                generated = subprocess.run(convert, cwd=bench, stdout=stream, stderr=errors,
                                           timeout=timeout).returncode == 0
            except subprocess.TimeoutExpired:
                generated = False
                errors.write(b'TIMEOUT\n')
    if not generated:
        return 'GENERATOR_FAIL'
    if not command(['iverilog', '-g2012', '-s', 'dut_tb', '-o', 'sim', 'dut.v', 'tb.v'],
                   bench, bench / 'compile.log', timeout):
        return 'COMPILE_FAIL'
    strict = command(['vvp', 'sim'], bench, bench / 'replay.log', timeout)
    if strict and 'the lowering agrees with the trace' in (bench / 'replay.log').read_text(errors='replace'):
        status = 'PASS'
    elif command([sys.executable, str(ROOT / 'tools/cosim/qualify_ready.py'), 'dut.ports', 'tb.v', 'transfer_tb.v'],
                 bench, bench / 'qualify.log', timeout) and command(
        ['iverilog', '-g2012', '-s', 'dut_tb', '-o', 'transfer_sim', 'dut.v', 'transfer_tb.v'],
        bench, bench / 'transfer_compile.log', timeout) and command(
        ['vvp', 'transfer_sim'], bench, bench / 'transfer_replay.log', timeout) and 'the lowering agrees with the trace' in (bench / 'transfer_replay.log').read_text(errors='replace'):
        status = 'PASS_IDLE_READY'
    else:
        return 'MISMATCH'
    if not keep:
        for name in ('trace.vcd', 'trace.fst', 'vectors.hex', 'sim', 'transfer_sim', 'dut.v', 'tb.v', 'transfer_tb.v'):
            (bench / name).unlink(missing_ok=True)
    return status


def replay_combination(bench, timeout, keep):
    ports = [line.split() for line in (bench / 'dut.ports').read_text().splitlines()]
    declarations, connections, inputs, outputs = [], [], [], []
    for name, direction, width, *_ in ports:
        width = int(width)
        size = f'[{width - 1}:0] ' if width > 1 else ''
        connections.append(f'.{name}({name})')
        if direction == 'clock' or name == 'rst':
            declarations.append(f'reg {name} = 0;')
        elif direction == 'in':
            declarations.append(f'reg {size}{name};')
            inputs.append((name, width))
        elif direction == 'out':
            declarations.append(f'wire {size}{name};')
            outputs.append((name, width))
        else:
            raise ValueError(f'not a combinational port: {name} {direction}')
    if len(outputs) != 1:
        raise ValueError('expected one combinational result')
    result, width = outputs[0]
    total = sum(w for _, w in inputs) + width
    fields = ', '.join(name for name, _ in inputs)
    code = ['`timescale 1ns/1ps', 'module dut_tb;', *declarations,
            f'dut uut({", ".join(connections)});', f'reg [{total - 1}:0] vector;',
            f'reg [{width - 1}:0] expected;', 'integer fd, count, n;', 'initial begin',
            'fd=$fopen("vectors.bin", "r");', 'if (!fd) $fatal(1,"no vectors");', 'count=0;',
            'while (!$feof(fd)) begin', 'n=$fscanf(fd,"%b",vector);', 'if (n == 1) begin',
            f'{{{fields}, expected}}=vector;', '#1;',
            f'if ({result} !== expected) $fatal(1,"vector %0d: expected %h got %h", count, expected, {result});',
            'count=count+1;', 'end else if (!$feof(fd)) $fatal(1,"invalid vector");', 'end',
            'if (count == 0) $fatal(1,"no vectors checked");',
            '$display("the lowering agrees with the trace (%0d vectors)", count);', '$finish;',
            'end', 'endmodule']
    (bench / 'tb.v').write_text('\n'.join(code) + '\n')
    if not command(['iverilog', '-g2012', '-s', 'dut_tb', '-o', 'sim', 'dut.v', 'tb.v'],
                   bench, bench / 'compile.log', timeout):
        return 'COMPILE_FAIL'
    if not command(['vvp', 'sim'], bench, bench / 'replay.log', timeout):
        return 'MISMATCH'
    if 'the lowering agrees with the trace' not in (bench / 'replay.log').read_text(errors='replace'):
        return 'MISMATCH'
    if not keep:
        for name in ('vectors.bin', 'sim', 'dut.v', 'tb.v'):
            (bench / name).unlink(missing_ok=True)
    return 'PASS'


def execute_case(case, directory, fst2tb, timeout, keep):
    suite, test, executable, ignored = case
    if ignored:
        return suite, test, 'IGNORED', 0, ''
    env = dict(os.environ, GLAUCIDE_COSIM_DIR=str(directory))
    if not command([executable, test, '--exact'], ROOT / 'rtl', directory / 'rust.log', timeout, env):
        reason = 'RUST_TIMEOUT' if (directory / 'rust.log').read_text(errors='replace').endswith('TIMEOUT\n') else 'RUST_FAIL'
        return suite, test, reason, 0, ''
    if '1 passed; 0 failed' not in (directory / 'rust.log').read_text(errors='replace'):
        return suite, test, 'NO_TEST', 0, ''
    benches = list(sorted(directory.glob('bench-*'))) + list(sorted(directory.glob('comb-*')))
    generated = list(sorted(directory.glob('compile-*')))
    if (directory / 'trace.fst').exists():
        benches.append(directory)
    if not benches and not generated:
        with (ROOT / 'tools/cosim/host_tests.csv').open() as stream:
            for row in csv.DictReader(stream):
                if (row['suite'], row['test']) == (suite, test):
                    return suite, test, 'HOST_ONLY', 0, row['reason']
        return suite, test, 'NO_TRACE', 0, ''
    status = []
    for bench in benches:
        if bench.name.startswith("comb-"):
            status.append(replay_combination(bench, timeout, keep))
        else:
            status.append(replay_bench(bench, fst2tb, timeout, keep))
    for design in generated:
        module = (design / "module.txt").read_text().strip()
        ok = command(["iverilog", "-g2012", "-s", module, "-tnull", "dut.v"], design, design / "compile.log", timeout)
        status.append("COMPILE_ONLY" if ok else "COMPILE_FAIL")
    if all(s in ('PASS', 'PASS_IDLE_READY', 'COMPILE_ONLY') for s in status):
        result = 'COMPILE_ONLY' if not benches else ('PASS_IDLE_READY' if 'PASS_IDLE_READY' in status else 'PASS')
    else:
        result = 'REPLAY_FAIL'
    return suite, test, result, len(benches), ';'.join(sorted(set(status)))


def run_case(case, work, fst2tb, timeout, keep):
    suite, test, _, ignored = case
    if ignored:
        return suite, test, 'IGNORED', 0, ''
    directory = work / suite / test.replace('::', '__')
    directory.mkdir(parents=True, exist_ok=True)
    if keep:
        return execute_case(case, directory, fst2tb, timeout, keep)
    # Large transient VCD/netlist/vector files live in a temporary directory.
    # Copy only diagnostic logs and metadata to the durable campaign report.
    # --keep retains complete artifacts for a targeted investigation.
    with tempfile.TemporaryDirectory(prefix='glaucide-replay-') as name:
        temporary = Path(name)
        try:
            return execute_case(case, temporary, fst2tb, timeout, keep)
        finally:
            for path in temporary.rglob('*'):
                if path.is_file() and (path.suffix == '.log' or path.name in ('type.txt', 'dut.ports', 'module.txt')):
                    dest = directory / path.relative_to(temporary)
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    if path.suffix == ".log" and path.stat().st_size > 1_048_576:
                        with path.open("rb") as src, dest.open("wb") as dst:
                            dst.write(src.read(524_288))
                            dst.write(b"\n[large log truncated; use --keep for the complete artifact]\n")
                            src.seek(-524_288, os.SEEK_END)
                            dst.write(src.read())
                    else:
                        shutil.copyfile(path, dest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='*', help='suite:test or suite (default all)')
    parser.add_argument('--jobs', type=int, default=min(2, os.cpu_count() or 1))
    parser.add_argument('--timeout', type=int, default=300)
    parser.add_argument('--keep', action='store_true')
    parser.add_argument('--shard', help='zero-based INDEX/COUNT for parallel CI workers')
    parser.add_argument('--exclude', action='append', default=[], help='skip a suite in a split campaign')
    parser.add_argument('--previous', type=Path, action='append', default=[], help='skip successes recorded in a prior campaign')
    args = parser.parse_args()
    output = Path(os.environ.get('GLAUCIDE_COSIM_OUTPUT', ROOT / 'out/cosim')).resolve()
    output.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='full.', dir=output))
    tool_target = Path(os.environ.get('COSIM_TOOL_TARGET_DIR', output / 'tool-target')).resolve()
    subprocess.run(['cargo', 'build', '--locked', '--release', '--manifest-path',
                    'tools/cargo/fst2tb/Cargo.toml', '--target-dir', str(tool_target)], cwd=ROOT, check=True)
    fst2tb = str(tool_target / 'release/fst2tb')
    cases = [c for c in inventory() if c[0] not in args.exclude]
    previous = set()
    for path in args.previous:
        with path.open() as stream:
            previous.update((row["suite"], row["test"]) for row in csv.DictReader(stream)
                            if row["result"] in ("PASS", "PASS_IDLE_READY", "COMPILE_ONLY", "IGNORED", "HOST_ONLY"))
    cases = [c for c in cases if (c[0], c[1]) not in previous]
    if args.cases:
        cases = [c for c in cases if any(selector == c[0] or selector == f'{c[0]}:{c[1]}' for selector in args.cases)]
    if args.shard:
        index, count = map(int, args.shard.split("/"))
        if count <= 0 or not 0 <= index < count:
            parser.error("--shard must be INDEX/COUNT with 0 <= INDEX < COUNT")
        cases = [case for i, case in enumerate(cases) if i % count == index]
    if not cases:
        raise SystemExit('No matching tests')
    print(f'{len(cases)} tests; artifacts {work}', flush=True)
    failures = 0
    with (work / 'results.csv').open('w', newline='') as stream, concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        writer = csv.writer(stream)
        writer.writerow(['suite', 'test', 'result', 'benches', 'details'])
        pending = {executor.submit(run_case, case, work, fst2tb, args.timeout, args.keep): case for case in cases}
        for future in concurrent.futures.as_completed(pending):
            case = pending[future]
            try:
                row = future.result()
            except Exception as error:
                row = (case[0], case[1], 'ERROR', 0, repr(error))
            writer.writerow(row)
            stream.flush()
            failures += row[2] not in ('PASS', 'PASS_IDLE_READY', 'IGNORED', 'COMPILE_ONLY', 'HOST_ONLY')
            print(f'{row[0]}:{row[1]} {row[2]} ({row[3]})', flush=True)
    print(f'{failures} cases without a successful replay; {work / "results.csv"}', flush=True)
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
