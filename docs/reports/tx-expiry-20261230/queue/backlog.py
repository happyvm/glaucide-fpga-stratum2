#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolate incomplete Ethernet work before T3, using a local HDL copy only."""
import argparse
import csv
from pathlib import Path
import sys

from train import build, inspect, score, simulate, stimulus, PORT, Q
from positions import replace_one

PLAN = ['n4', 'e4', 'e6', 'e4', 's6', 'n4', 's4', 'n6']
TRACE = """
  integer blocked_samples = 0;
  always @(posedge clk) if (!rst && core.tx_path.store.full)
    blocked_samples <= blocked_samples + 1;
  always @(posedge clk_net) if (!rst_net) begin
    if (core.body_len != 0)
      $display("X02 FCS %0d %h %h", $time, core.body_len, core.lat.remaining);
    if (core.server.send_o && core.server.at40)
      $display("X02 WORK %0d %h %h", $time, core.lat.queued, blocked_samples);
    if (core.route.take)
      $display("X02 GRANT %0d %h", $time, core.lat.remaining);
  end
"""


def compile_model(rtl, folder, threshold, guard):
    folder.mkdir(parents=True, exist_ok=True)
    text = rtl.read_text()
    if threshold:
        # Diagnostic only. Change admission, never interrupt a frame.
        text = replace_one(text, '  assign take = ((is_idle & meta_valid) & room);',
                           '  assign take = ((is_idle & meta_valid) & room) & '
                           f"(arty_channels_tb.dut.core.lat.remaining < 16'd{threshold});")
    if guard:
        # Keep the route idle for a fixed time after its last payload word.
        needle = '  assign take = ((is_idle & meta_valid) & room)'
        delay = f'''  reg [7:0] wait_after = 0;
  always @(posedge clk_net) begin
    if (rst_net) wait_after <= 0;
    else if (end_w) wait_after <= 8'd{guard};
    else if (wait_after != 0) wait_after <= wait_after - 1;
  end
'''
        text = replace_one(text, needle, delay + needle + ' & (wait_after == 0)')
    model = folder / 'probe.v'
    model.write_text(text.replace('endmodule', TRACE+'endmodule', 1))
    build(model, folder, True)


def rows(lines, threshold, hold, echoes):
    values = inspect(lines, PLAN, echoes, hold, 4000)
    ev = score._events(lines)
    assert len(ev['FCS']) == len(PLAN)+1 and len(ev['GRANT']) == len(ev['T3']) == 5
    assert len(ev['DROP']) == int(hold != 0)
    packets = list(score._packets(ev['WORD'], True))
    k = 0
    for j, (commit, raw, _) in enumerate(packets):
        pkt = score._ntp(raw)
        assert len(raw) == ev['FCS'][j][1]+4 and commit > ev['FCS'][j][0]
        if pkt is None:
            continue
        i = pkt.dport-PORT
        grant, left = ev['GRANT'][k]
        t3, value, _, usage = ev['T3'][k]
        t, queued, full = ev['WORK'][k]
        assert t == t3 and not usage and value == pkt.times[2]
        assert grant < t3 < commit
        assert not threshold or left < threshold
        k += 1
        (launch,) = ev['TAKE'][j]
        err = round((value-ev['CAP'][j][-1])*1e9/Q, 3)
        visible = not (hold and i == 1)
        prior = sum(t3 <= row[0] for row in ev['FCS'][:j])
        yield [threshold, hold, i, PLAN[i-1], grant, t3, queued, full, prior,
               ev['FCS'][j][0], commit, launch, int(visible), err if visible else '']
    assert k == 5 and values[2] == 3


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--recheck', action='store_true')
    parser.add_argument('--thresholds', nargs='+', type=int, default=[0, 16384, 12288, 8192])
    parser.add_argument('--holds', nargs='+', type=int, default=[425000, 0])
    parser.add_argument('--guard', type=int, default=0, help='NET cycles after end_w')
    args = parser.parse_args()
    if not 0 <= args.guard <= 255 or any(not 0 <= n < 65536 for n in args.thresholds):
        parser.error('guard must fit u8 and thresholds must fit u16')
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('guard_net threshold hold_ns request profile grant_ns freeze_ns queued_net full_sys missing_fcs fcs_ns commit_ns slot_ns sent error_ns'.split())
    for threshold in args.thresholds:
        folder = args.work.resolve()/str(threshold)
        if not args.recheck:
            compile_model(args.rtl.resolve(), folder, threshold, args.guard)
        path = folder / 'mii.hex'
        echoes = stimulus(path, PLAN, 1452, 0)
        with path.open('a') as f:
            f.write('00\n' * 17500)
        for hold in args.holds:
            lines = ((folder / f'00-{hold}.log').read_text().splitlines() if args.recheck
                     else simulate(folder, 0, hold))
            out.writerows([args.guard, *row] for row in rows(lines, threshold, hold, echoes))
            sys.stdout.flush()


if __name__ == '__main__':
    main()
