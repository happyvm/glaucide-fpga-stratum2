#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the individually ignored 500 ppm test using a lossless constant-delta trace."""
import concurrent.futures
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[5]
CASE = 'trim_500_ppm_over_one_second'


def once(text, key, value):
    if text.count(key) != 1:
        raise ValueError(key)
    return text.replace(key, value)


def prepare(inventory, work):
    # Use the same libraries as the Cargo test binary. Instrument only a private
    # copy of the test to record the first value, next delta, count and last value.
    libs = {}
    locations = set()
    for line in inventory.read_text().splitlines():
        obj = json.loads(line)
        if obj['reason'] != 'compiler-artifact':
            continue
        name = obj['target']['name']
        if name == 'clock_disc' and obj.get('executable'):
            binary = obj['executable']
        for path in map(Path, obj['filenames']):
            if path.suffix in ('.rlib', '.so'):
                locations.add(path.parent)
                if name in ('ntp_fpga', 'txhdl'):
                    libs[name] = path
    capture = work/'capture'
    capture.mkdir()
    subprocess.run([binary, '--exact', 'latency_is_one_cycle'], cwd=ROOT/'rtl', check=True,
                   env=dict(os.environ, GLAUCIDE_COSIM_DIR=str(capture)))
    src = ROOT/'rtl/tests/clock_disc.rs'
    code = once(src.read_text(), 'support/cosim.rs', str(src.parent/'support/cosim.rs'))
    code = once(code, '''        let (t0, _) = b.cycle(trim, None);
        for _ in 1..CLK_HZ {
            b.cycle(trim, None);
        }
        let (t1, _) = b.cycle(0, None);''', '''        let (t0, s) = b.cycle(trim, None);
        assert!(!s);
        let (second, s) = b.cycle(trim, None);
        assert!(!s);
        let delta = second - t0;
        for i in 2..CLK_HZ {
            assert_eq!(b.cycle(trim, None), (t0 + i*delta, false));
        }
        let (t1, s) = b.cycle(0, None);
        assert!(!s);
        assert_eq!(t1, t0 + CLK_HZ*delta);
        println!("TRACE {:08x} {} {:024x} {:024x} {:024x}", trim as u32, CLK_HZ, t0, delta, t1);''')
    (work/'clock.rs').write_text(code)
    args = ['rustc', '--test', '--edition=2021', '-Copt-level=1', 'clock.rs', '-o', 'rust-clock']
    for path in sorted(locations):
        args.extend(['-L', f'dependency={path}'])
    for name in ['ntp_fpga', 'txhdl']:
        args.extend(['--extern', f'{name}={libs[name]}'])
    subprocess.run(args, cwd=work, check=True)
    trace = subprocess.check_output([work/'rust-clock', '--exact', CASE, '--ignored', '--nocapture'],
                                    cwd=work, text=True)
    (work/'rust.log').write_text(trace)
    rows = re.findall(r'^TRACE ([0-9a-f]{8}) (\d+) (\w+) (\w+) (\w+)$', trace, re.M)
    if len(rows) != 2 or [int(row[0], 16) >> 31 for row in rows] != [0, 1]:
        raise ValueError('incomplete clock trace')
    return rows


def replay(row):
    trim, steps, initial, delta, last = row
    if int(steps) != 100_000_000:
        raise ValueError(steps)
    name = 'clock-' + trim
    (work/(name+'.sv')).write_text(f"""
module compare;
    reg clk = 0;
    reg [31:0] trim = 32'h{trim};
    wire [95:0] acc;
    wire stepped;
    reg [95:0] expected = 96'h{initial};
    dut clock(.clk(clk), .rst(1'b0), .trim(trim), .step(96'b0), .step_en(1'b0),
              .time_rw(acc), .stepped(stepped));
    integer i;
    initial begin
        for (i = 0; i <= {steps}; i = i+1) begin
            if (i == {steps}) trim = 0;
            #1;
            if (acc !== expected || stepped !== 1'b0) $fatal(1, "difference at %d", i);
            if (i == {steps} && acc !== 96'h{last}) $fatal(1, "final sample");
            clk = 1;
            #1 clk = 0;
            expected = expected + 96'h{delta};
        end
        $display("PASS trim={trim} samples=%0d", i);
        $finish;
    end
endmodule
""")
    subprocess.run(['iverilog', '-g2012', '-s', 'compare', '-o', name,
                    'capture/bench-0000/dut.v', name+'.sv'], cwd=work, check=True)
    with (work/(name+'.log')).open('w') as stream:
        subprocess.run(['vvp', name], cwd=work, check=True, stdout=stream)
    result = (work/(name+'.log')).read_text().splitlines()[0]
    if result != f'PASS trim={trim} samples=100000001':
        raise ValueError(result)
    return result


if __name__ == '__main__':
    inventory, work = map(lambda x: Path(x).resolve(), sys.argv[1:])
    work.mkdir(parents=True)
    rows = prepare(inventory, work)
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for result in pool.map(replay, rows):
            print(result)
