#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inventory and replay Rust integration-test benches individually."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
import random
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[2]
CACHE_DIR = None
CACHE_LOCK = threading.Lock()
CACHE_KEYS = {}


def command(args, cwd, log, timeout, env=None):
    with log.open('wb') as stream:
        try:
            return subprocess.run(args, cwd=cwd, stdout=stream, stderr=subprocess.STDOUT,
                                  env=env, timeout=timeout).returncode == 0
        except subprocess.TimeoutExpired:
            stream.write(b'\nTIMEOUT\n')
            return False


def inventory(path=None):
    if path is None:
        result = subprocess.run(['cargo', 'test', '--locked', '-p', 'ntp_fpga', '--no-run',
                                 '--message-format=json'], cwd=ROOT, stdout=subprocess.PIPE,
                                text=True, check=True)
        lines = result.stdout.splitlines()
    else:
        lines = path.read_text().splitlines()
    tests = []
    for line in lines:
        try:
            item = json.loads(line)
        except json.JSONDecodeError:
            if path is not None and line == lines[-1]:
                continue  # a build may still be writing the final line
            raise
        target = item.get('target', {})
        if item.get('reason') != 'compiler-artifact' or not item.get('profile', {}).get('test') or not item.get('executable'):
            continue
        # A workspace inventory also contains dependency test targets.
        if 'ntp_fpga' not in item.get('package_id', ''):
            continue
        executable = item['executable']
        suite = target['name']
        names = subprocess.check_output([executable, '--list', '--format', 'terse'], text=True)
        ignored = subprocess.check_output([executable, '--ignored', '--list', '--format', 'terse'], text=True)
        skipped = {line.removesuffix(': test') for line in ignored.splitlines() if line.endswith(': test')}
        tests.extend((suite, line.removesuffix(': test'), executable, line.removesuffix(': test') in skipped)
                     for line in names.splitlines() if line.endswith(': test'))
    return sorted(set(tests))


def fingerprints(cases, fst2tb):
    """Bind local resume records to the binaries and replay rules actually used."""
    def digest(path):
        h = hashlib.sha256()
        with Path(path).open('rb') as stream:
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                h.update(block)
        return h.hexdigest()

    tools = [Path(__file__).with_name(name) for name in
             ('replay.py', 'qualify_ready.py', 'event_replay.py', 'stream_replay.py', 'host_tests.csv')]
    tools.extend([fst2tb, sys.executable])
    tools.extend(shutil.which(name) for name in ('iverilog', 'vvp', 'verilator'))
    common = [digest(tool) if tool else None for tool in tools]
    binaries = {exe: digest(exe) for exe in {case[2] for case in cases}}
    result = {}
    for suite, name, exe, ignored in cases:
        key = suite, name
        if key in result:
            raise ValueError(f'ambiguous Cargo test identity: {key}')
        inputs = json.dumps([common, suite, name, binaries[exe], ignored]).encode()
        result[key] = hashlib.sha256(inputs).hexdigest()
    return result


def previous_successes(path, inputs, ignored):
    """Partial reports are useful, but a truncated row cannot establish coverage."""
    seen, passed = set(), set()
    with Path(__file__).with_name('host_tests.csv').open(newline='') as stream:
        host = {(r['suite'], r['test']): r['reason'] for r in csv.DictReader(stream)}
    with path.open(newline='') as stream:
        reader = csv.DictReader(stream)
        if 'inputs_sha256' not in (reader.fieldnames or ()):
            print(f'{path}: no input fingerprints, rerunning selected tests', file=sys.stderr)
            return passed
        for row in reader:
            key = row.get('suite'), row.get('test')
            if key not in inputs:
                continue
            if key in seen:
                raise ValueError(f'duplicate result for {key} in {path}')
            seen.add(key)
            if None in row or row.get('inputs_sha256') != inputs[key]:
                continue
            status, details = row.get('result'), row.get('details')
            number = row.get('benches') or ''
            if not number.isascii() or not number.isdecimal() or details is None:
                continue
            if key in ignored:
                ok = status == 'IGNORED' and number == '0' and not details
            elif status in ('PASS', 'PASS_IDLE_READY'):
                labels = set(details.split(';'))
                ok = (number.strip('0') != '' and status in labels and
                      labels <= {'PASS', 'COMPILE_ONLY', status})
            else:
                ok = number == '0' and ((status == 'COMPILE_ONLY' and details == status) or
                                        (status == 'HOST_ONLY' and host.get(key) == details))
            if ok:
                passed.add(key)
    return passed


def build_simulation(bench, tb, backend, timeout, log):
    """Compile a generated testbench once per exact design and clock shape."""
    digest = hashlib.sha256()
    digest.update(backend.encode())
    for path in (bench / 'dut.v', bench / tb):
        digest.update(path.read_bytes())
    key = digest.hexdigest()
    with CACHE_LOCK:
        lock = CACHE_KEYS.setdefault(key, threading.Lock())
    with lock:
        cache = CACHE_DIR if CACHE_DIR is not None else bench
        cache.mkdir(parents=True, exist_ok=True)
        binary = cache / f'{backend}-{key}'
        if binary.exists():
            log.write_text(f'Reused {backend} executable {key}\n')
        elif backend == 'iverilog':
            if not command(['iverilog', '-g2012', '-s', 'dut_tb', '-o', str(binary), 'dut.v', tb],
                           bench, log, timeout):
                binary.unlink(missing_ok=True)
                return None
        else:
            with tempfile.TemporaryDirectory(prefix='verilate-', dir=cache) as build:
                args = ['verilator', '--binary', '--timing', '-Wno-fatal', '--top-module', 'dut_tb',
                        '--Mdir', build, '--build-jobs', '2', '-o', 'replay', 'dut.v', tb]
                if not command(args, bench, log, timeout):
                    return None
                shutil.copyfile(Path(build) / 'replay', binary)
                binary.chmod(0o700)
    return ['vvp', str(binary)] if backend == 'iverilog' else [str(binary)]


def replay_bench(bench, fst2tb, timeout, keep):
    tb = bench / 'tb.v'
    trace = bench / 'trace.vcd'
    long = trace.exists() and trace.stat().st_size >= 8 * 1024 * 1024
    clocks = [line.split()[0] for line in (bench / 'dut.ports').read_text().splitlines() if len(line.split()) >= 2 and line.split()[1] == 'clock']
    converter = 'event_replay.py' if len(clocks) > 1 or (clocks and clocks[0] != 'clk') else 'stream_replay.py'
    # Streaming also keeps the testbench independent of trace length, allowing
    # compile reuse. Use upstream fst2tb for exceptionally short waveforms
    # whose clock period cannot yet be inferred.
    generated = False
    if trace.exists():
        generated = command([sys.executable, str(ROOT / 'tools/cosim' / converter), '.'],
                            bench, bench / 'generator.log', timeout)
        if not generated and (long or 'not enough' not in (bench / 'generator.log').read_text(errors='replace')):
            return 'GENERATOR_FAIL'
    if not generated:
        trace_name = 'trace.vcd' if trace.exists() else 'trace.fst'
        convert = [fst2tb, trace_name, 'dut.ports', 'dut', 'dut', '--verilog', 'vectors.hex', 'vectors.hex']
        if shutil.which('prlimit'):
            convert = ['prlimit', '--as=4294967296', '--', *convert]
        with tb.open('wb') as stream, (bench / 'generator.log').open('ab') as errors:
            try:
                generated = subprocess.run(convert, cwd=bench, stdout=stream, stderr=errors,
                                           timeout=timeout).returncode == 0
            except subprocess.TimeoutExpired:
                generated = False
                errors.write(b'TIMEOUT\n')
    if not generated:
        return 'GENERATOR_FAIL'
    if not keep:
        # The simulator and the qualified retry only consume the generated
        # vectors. Release the raw waveform before compilation and replay.
        trace.unlink(missing_ok=True)
        (bench / 'trace.fst').unlink(missing_ok=True)
    extensive = long or (bench / 'vectors.hex').stat().st_size >= 8 * 1024 * 1024
    backend = 'verilator' if extensive and shutil.which('verilator') else 'iverilog'
    executable = build_simulation(bench, 'tb.v', backend, timeout, bench / 'compile.log')
    if executable is None and backend == 'verilator':
        backend = 'iverilog'
        executable = build_simulation(bench, 'tb.v', backend, timeout, bench / 'fallback_compile.log')
    if executable is None:
        return 'COMPILE_FAIL'
    (bench / 'backend.txt').write_text(backend + '\n')
    strict = command(executable, bench, bench / 'replay.log', timeout)
    if strict and 'the lowering agrees with the trace' in (bench / 'replay.log').read_text(errors='replace'):
        status = 'PASS'
    elif command([sys.executable, str(ROOT / 'tools/cosim/qualify_ready.py'), 'dut.ports', 'tb.v', 'transfer_tb.v'],
                 bench, bench / 'qualify.log', timeout):
        transfer = build_simulation(bench, 'transfer_tb.v', backend, timeout, bench / 'transfer_compile.log')
        if transfer and command(transfer, bench, bench / 'transfer_replay.log', timeout) and 'the lowering agrees with the trace' in (bench / 'transfer_replay.log').read_text(errors='replace'):
            status = 'PASS_IDLE_READY'
        else:
            return 'MISMATCH'
    else:
        return 'MISMATCH'
    if not keep:
        for name in ('trace.vcd', 'trace.fst', 'vectors.hex', 'sim', 'transfer_sim', 'dut.v', 'tb.v', 'transfer_tb.v', 'replay.meta'):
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
                if path.is_file() and (path.suffix == '.log' or path.name in ('type.txt', 'dut.ports', 'module.txt', 'backend.txt')):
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
    if os.name == "posix":
        import resource
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('cases', nargs='*', help='suite:test or suite (default all)')
    parser.add_argument('--jobs', type=int, default=min(2, os.cpu_count() or 1))
    parser.add_argument('--timeout', type=int, default=300)
    parser.add_argument('--keep', action='store_true')
    parser.add_argument('--inventory', type=Path, help='reuse JSON output of cargo test --no-run --message-format=json')
    parser.add_argument('--shard', help='zero-based INDEX/COUNT for parallel local workers')
    parser.add_argument('--exclude', action='append', default=[], help='skip a suite in a split campaign')
    parser.add_argument('--exclude-case', action='append', default=[], help='skip an exact suite:test in a split campaign')
    parser.add_argument('--previous', type=Path, action='append', default=[], help='skip successes recorded in a prior campaign')
    args = parser.parse_args()
    output = Path(os.environ.get('GLAUCIDE_COSIM_OUTPUT', ROOT / 'out/cosim')).resolve()
    output.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix='full.', dir=output))
    tool_target = Path(os.environ.get('COSIM_TOOL_TARGET_DIR', output / 'tool-target')).resolve()
    subprocess.run(['cargo', 'build', '--locked', '--release', '--manifest-path',
                    'tools/cargo/fst2tb/Cargo.toml', '--target-dir', str(tool_target)], cwd=ROOT, check=True)
    fst2tb = str(tool_target / 'release/fst2tb')
    if args.inventory and not args.cases:
        records = args.inventory.read_text().splitlines()
        if not records or not json.loads(records[-1]).get("success", False):
            parser.error("a full replay requires a completed successful Cargo inventory")
    available = inventory(args.inventory)
    for selector in args.cases:
        if not any(selector == c[0] or selector == f'{c[0]}:{c[1]}' for c in available):
            parser.error(f'test selector not present in inventory: {selector}')
    cases = [c for c in available if c[0] not in args.exclude and f'{c[0]}:{c[1]}' not in args.exclude_case]
    if args.cases:
        cases = [c for c in cases if any(selector == c[0] or selector == f'{c[0]}:{c[1]}' for selector in args.cases)]
    if args.shard:
        index, count = map(int, args.shard.split("/"))
        if count <= 0 or not 0 <= index < count:
            parser.error("--shard must be INDEX/COUNT with 0 <= INDEX < COUNT")
        cases = [case for i, case in enumerate(cases) if i % count == index]
    if not cases:
        raise SystemExit('No matching tests')
    inputs = fingerprints(cases, fst2tb)
    ignored = {c[:2] for c in cases if c[3]}
    previous = set()
    for path in args.previous:
        previous.update(previous_successes(path, inputs, ignored))
    cases = [c for c in cases if c[:2] not in previous]
    if not cases:
        print(f'All {len(previous)} selected cases already covered')
        return 0
    # Mix suites so a set of unusually long scenarios does not occupy every
    # worker before independent short cases have an opportunity to run.
    random.Random(0).shuffle(cases)
    print(f'{len(cases)} tests; artifacts {work}', flush=True)
    failures = 0
    global CACHE_DIR
    with tempfile.TemporaryDirectory(prefix='glaucide-compiled-') as compiled, (work / 'results.csv').open('w', newline='') as stream, concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as executor:
        CACHE_DIR = Path(compiled)
        writer = csv.writer(stream)
        writer.writerow(['suite', 'test', 'result', 'benches', 'details', 'inputs_sha256'])
        pending = {executor.submit(run_case, case, work, fst2tb, args.timeout, args.keep): case for case in cases}
        for future in concurrent.futures.as_completed(pending):
            case = pending[future]
            try:
                row = future.result()
            except Exception as error:
                row = (case[0], case[1], 'ERROR', 0, repr(error))
            writer.writerow((*row, inputs[case[:2]]))
            stream.flush()
            failures += row[2] not in ('PASS', 'PASS_IDLE_READY', 'IGNORED', 'COMPILE_ONLY', 'HOST_ONLY')
            print(f'{row[0]}:{row[1]} {row[2]} ({row[3]})', flush=True)
    print(f'{failures} cases without a successful replay; {work / "results.csv"}', flush=True)
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
