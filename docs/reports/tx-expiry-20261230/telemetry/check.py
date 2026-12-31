#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check physical launch events separately from successful UART samples."""
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'stall'))
import positions
import mix

MONITOR = '''
  always @(posedge clk_net) if (!rst_net) begin
    if (core.debug_load_events[4]) $display("MARK %0d", $time);
    if (core.debug_load_events[3]) $fatal(1, "unexpected underrun");
  end
  always @(core.debug_sfd_toggle) if (!rst && $time > 0)
    $display("LATENCY %0d %h", $time, core.debug_sfd_sample);
'''


def instrument(profile, folder, flag):
    sources = subprocess.check_output(['tclsh', HERE/'instrument.tcl', profile,
                                       folder, flag], text=True).splitlines()
    top = Path(sources[0]).read_text()
    assert '.tx_sfd(tx_sfd & ~tx_mute)' in top
    subprocess.run(['iverilog', '-g2012', '-tnull', '-s', 'arty_top',
                    sources[0], *sources[3:]], check=True)
    return top, sources[3:]


def main():
    profile, work = map(lambda x: Path(x).resolve(), sys.argv[1:])
    work.mkdir(parents=True, exist_ok=True)
    instrument(profile, work/'load', '--load-test')
    top, modules = instrument(profile, work/'debug', '--sfd-latency')
    assert '.tx_done(ok_e)' in top
    # Observe the actual debug generator. Port 20001 selects the signed
    # probe, 20002 its ordinary IPv4 successor. Never access a real UART.
    mix.PORT = positions.PORT = 20000
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('qualified position hold_ns pin_nibbles physical_sfd counted_sfd latency_samples'.split())
    for qualified in [True, False]:
        folder = work / ('fixed' if qualified else 'control')
        folder.mkdir(exist_ok=True)
        if not qualified:
            top = positions.replace_one(top, '.tx_sfd(tx_sfd & ~tx_mute)', '.tx_sfd(tx_sfd)')
        test = folder / 'instrumented.v'
        test.write_text(top.replace('endmodule', MONITOR+'endmodule', 1) +
                        ''.join('\n'+Path(source).read_text() for source in modules))
        positions.build(test, folder, True)
        cases = [(0, 0), (0, 100000), (19, 100000), (21, 100000), (22, 100000)]
        for position, hold in cases if qualified else [cases[1]]:
            lines = positions.simulate(folder, position, hold)
            row = positions.validate(lines, position, hold, True)
            marks = len(positions.samples(lines, 'MARK'))
            physical = 2 + int(row[9] >= 16)
            assert marks == (physical if qualified else physical+1)
            latencies = [int(word, 16) for _, word in positions.samples(lines, 'LATENCY')]
            assert [v >> 30 for v in latencies] == ([7, 4] if row[11] else [4])
            ev = positions.score._events(lines)
            assert [v & ((1 << 30)-1) for v in latencies] == [
                stamp-(tag & positions.score.MASK)
                for _, _, tag, stamp in ev['RETIRE'] if tag]
            writer.writerow([int(qualified), position, hold, row[9], physical, marks, len(latencies)])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
